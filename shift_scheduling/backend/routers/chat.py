"AskAI chat over a WebSocket, with the transcript saved when the socket closes"

import datetime
import json

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlmodel import Session

from db import engine
from models import AiChat, AiChatMessage
from auth.auth import user_from_token
from ai import ai_chat

router = APIRouter(tags=["ai chat"])


# What each AI tool changes, in the web app's RTK Query cache tags. The reply
# carries the tags of the tools that ran, so the page behind the chat panel
# refreshes itself instead of showing stale data until a manual reload.
TOOL_TAGS = {
    "create_department": ["Department", "Schedule"],
    "update_department": ["Department", "Schedule"],
    "delete_department": ["Department", "Schedule"],
    "create_staff": ["Staff", "Schedule", "Portal"],
    "update_staff": ["Staff", "Schedule", "Portal"],
    "delete_staff": ["Staff", "Schedule", "Portal"],
    "ai_scheduler": ["Schedule", "Portal"],
    "ai_update_scheduler": ["Schedule", "Portal"],
    "delete_schedule": ["Schedule", "Portal"],
}


def tool_failed(output: str) -> bool:
    "Whether a tool's JSON output is an error rather than a result"
    try:
        parsed = json.loads(output)
        # Some tools return an already-JSON string; look one level in
        if isinstance(parsed, str):
            parsed = json.loads(parsed)
    except (TypeError, ValueError):
        return False
    return isinstance(parsed, dict) and "error" in parsed


def changed_tags(trace: list[dict]) -> list[str]:
    "The cache tags touched by the tools that ran and succeeded"
    tags = []
    for call in trace:
        if tool_failed(call["output"]):
            continue
        for tag in TOOL_TAGS.get(call["name"], []):
            if tag not in tags:
                tags.append(tag)
    return tags


class ChatTranscript:
    "An AskAI chat collected in memory while its socket is open, saved once at the end"

    def __init__(self, user_id: int):
        self.user_id = user_id
        self.started_at = datetime.datetime.now()
        self.entries: list[dict] = []

    def add(self, role: str, content: str, *, is_error: bool = False, **tool):
        self.entries.append(
            {
                "role": role,
                "content": content or "",
                "is_error": is_error,
                "created_at": datetime.datetime.now(),
                **tool,
            }
        )

    def add_tools(self, trace: list[dict]):
        for call in trace:
            self.add(
                "tool",
                call["output"][:4000],
                is_error=tool_failed(call["output"]),
                tool_name=call["name"],
                tool_arguments=call["arguments"],
            )

    def save(self):
        "Nothing is saved for a chat where the user never said anything"
        if not any(e["role"] == "user" for e in self.entries):
            return
        try:
            with Session(engine) as db:
                chat = AiChat(
                    user_id=self.user_id,
                    started_at=self.started_at,
                    ended_at=datetime.datetime.now(),
                    message_count=sum(
                        e["role"] in ("user", "assistant") for e in self.entries
                    ),
                    tool_call_count=sum(e["role"] == "tool" for e in self.entries),
                    error_count=sum(e["is_error"] for e in self.entries),
                )
                chat.messages = [
                    AiChatMessage(position=i, **entry)
                    for i, entry in enumerate(self.entries)
                ]
                db.add(chat)
                db.commit()
        except Exception as e:
            # Losing a transcript must never surface as a chat error
            print(f"could not save AI chat: {e!r}")


@router.websocket("/chat_ws")
async def chat_endpoint(websocket: WebSocket):
    # Browsers can't set headers on a WebSocket, so the JWT comes as ?token=.
    # A short session: don't hold a DB connection for the socket's lifetime.
    token = websocket.query_params.get("token")
    with Session(engine) as db:
        user = user_from_token(token, db) if token else None

    # Accept before closing so the client sees 4401, not a bare 1006.
    await websocket.accept()
    if user is None:
        await websocket.close(code=4401, reason="Unauthorized")
        return

    # The chat lives as long as this socket (the client doesn't persist it), so
    # it's kept in memory here and saved once, when the socket closes.
    transcript = ChatTranscript(user.id)

    try:
        while True:
            message = await websocket.receive_json()
            # The client sends {id, role: user|ai|error, text}; OpenAI wants
            # {role: user|assistant, content}. Error bubbles aren't conversation.
            input_list = [
                {
                    "role": "assistant" if item["role"] == "ai" else "user",
                    "content": item["text"],
                }
                for item in message.get("input_list", [])
                if item.get("role") in ("user", "ai")
            ]
            user_text = message.get("current_message") or next(
                (i["content"] for i in reversed(input_list) if i["role"] == "user"), ""
            )
            transcript.add("user", user_text)

            trace = []
            try:
                ai_response = await ai_chat(
                    input_list=input_list, user=user, trace=trace
                )
                transcript.add_tools(trace)
                transcript.add("assistant", ai_response)
                await websocket.send_json(
                    {"message": ai_response, "changed": changed_tags(trace)}
                )
            except WebSocketDisconnect:
                raise
            except Exception as e:
                # print(f"chat error: {e!r}")
                # await websocket.send_json(
                #     {"error": "Something went wrong. Please try again."}
                # )
                transcript.add_tools(trace)
                transcript.add("error", repr(e)[:1000], is_error=True)
                input_list.append(
                    {
                        "role": "assistant",
                        "error": "Something went wrong. Please try again.",
                    }
                )
                trace = []
                ai_response = await ai_chat(
                    input_list=input_list, user=user, trace=trace
                )
                transcript.add_tools(trace)
                transcript.add("assistant", ai_response)
                await websocket.send_json(
                    {"message": ai_response, "changed": changed_tags(trace)}
                )
    except WebSocketDisconnect:
        pass
    finally:
        # Any way the chat ends — tab closed, reload, sign out, or a failure above.
        transcript.save()
