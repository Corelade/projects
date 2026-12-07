import random

# TODO
# Use _setattr_ to enforce various attribute expected types
"""
 - Define classes for DepartmentData and StaffData
 - Staff members have availability days
 - Some Departments should only require staff during specific shifts like only evenings or afternoons and evenings or morning, afternoon and evenings
"""

# NOTE
"""
     - Two different staff can have same name 
"""


class StaffData:
    """
    Each staff has a
    - Name
    - Contracted hours
    - Availability
    - Position (Associate, Management, Team Lead, Loss Protection) To Be Fully Implemented
    """

    staff_members: list["StaffData"] = []
    next_id = 1

    def __init__(
        self,
        name: str,
        position: str = "associate",
        shift_exclusion_list: list = [],
        day_exclusion_list: list = [],
        contract_hours: int = 40,
        min_hours: int = 8,
        id: int | None = None,
        *,
        unavailable:bool = False
    ):
        self.id = id
        # self.name = name
        self.name = name.lower()
        self.position = position.lower()
        self.contract_hours = contract_hours
        self.min_hours = min_hours
        self.hours_worked = 0
        self.shift_exclusion_list = shift_exclusion_list
        self.day_exclusion_list = day_exclusion_list
        self.working = False
        self.unavailable = unavailable

        # contract hours must be at least 8 hours
        if self.contract_hours < 8:
            raise ValueError("Contract hours must be at least 8 hours")

        if self.min_hours > self.contract_hours:
            raise ValueError(
                "Minimum workable hours can not be more than contract hours "
            )

        if not self._is_feasible():
            raise ValueError(
                "Contract hours exceed the staff member's available working hours."
            )

        if not self.id:
            self.id = StaffData.next_id
            StaffData.next_id += 1

        self.__class__.staff_members.append(self)

    @property
    def min_hours(self) -> int:
        return self._min_hours

    @min_hours.setter
    def min_hours(self, value: int):
        if not (8 <= value <= self.contract_hours):
            raise ValueError(f"min_hours for {self.name} must be between 8 and {self.contract_hours}.")
        self._min_hours = value

    @classmethod
    def list_staff_members(cls):
        return cls.staff_members
    
    @classmethod
    def reset(cls):
        cls.staff_members.clear()


    def add_hours(self):
        self.hours_worked += 4
        # return self.hours_worked

    def remove_hours(self):
        self.hours_worked -= 4
        # return self.hours_worked

    def is_valid(self):
        # return self.min_hours <= self.hours_worked <= self.contract_hours
        # return self.hours_worked <= self.contract_hours
        return self.hours_worked < self.contract_hours

    def _is_feasible(self):
        """
        Function to check if the initialization parameters are valid

         - Daily hours is the number of hours/shifts that a Staff can do daily: 12 is the maxinum num of hours a Staff can do daily (4 hour per shift * 3 shifts)
         - Available days is to check the days a Staff is available to work: 7 is the number of days in a week
        """
        daily_hours = 12 - (4 * len(self.shift_exclusion_list))
        available_days = 7 - len(self.day_exclusion_list)

        avail_hours = daily_hours * available_days

        # the contract hours should be more than the available hours they can work
        return (
            self.contract_hours <= avail_hours
            and avail_hours != 0
            and self.contract_hours != 0
        )

    @classmethod
    def remove_staff(cls, obj):
        cls.staff_members.remove(obj)
        return cls.staff_members

    def __eq__(self, other: object) -> bool:
        if isinstance(other, StaffData):
            return self.id == other.id
        # raise ValueError(
        #     "Obects are of different types. Requires same obect of type StaffData"
        # )
        return False

    def __str__(self):
        return self.name

    def __repr__(self) -> str:
        return self.name

    def __hash__(self) -> int:
        return hash(self.name)


class DepartmentData:
    """
    Each department has a
    - Name
    - Maximum number of staff at every given shift
    """

    departments: list["DepartmentData"] = []
    next_id = 1

    def __init__(
        self,
        name: str,
        max_staff: int,
        min_staff: int = 1,
        id: int = None,
    ):
        self.id = id
        self.name = name.lower()
        self.max_staff = max_staff
        self.min_staff = min_staff
        self.priority = ["afternoon", "evening"]
        self.staff_list = []
        if not self.name in [
            d.name for d in DepartmentData.departments
        ]:
            # raise ValueError("Department name exists already.")
            if not self.id:
                self.id = DepartmentData.next_id
                DepartmentData.next_id += 1
            self.__class__.departments.append(self)


    @classmethod
    def list_departments(cls):
        return cls.departments

    def add_staff(self, staff: StaffData):
        self.staff_list.append(staff)

    def is_valid(self, num_staff):
        # return self.min_staff <= len(self.staff_list) <= self.max_staff
        return self.min_staff <= num_staff <= self.max_staff

    def is_full(self):
        return self.min_staff == len(self.staff_list)
    
    @classmethod
    def remove_department(cls, obj):
        cls.departments.remove(obj)
        return cls.departments
    
    @classmethod
    def reset(cls):
        cls.departments.clear()

    def __str__(self):
        return self.name
        # return self.id

    def __repr__(self) -> str:
        return self.name

    def __eq__(self, other: object) -> bool:
        if isinstance(other, DepartmentData):
            return self.id == other.id
        # raise ValueError(
        #     "Obects are of different types. Requires same obect of type DepartmentData"
        # )
        return False

    def __hash__(self) -> int:
        return hash(self.name)
