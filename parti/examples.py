"""Worked programs: a small house, a cafe, a small office (one and
two storeys)."""
from .ir import Program, RoomProgram, RoomUse, Site, StairCore


def house() -> Program:
    return Program(
        building_type="house",
        site=Site(width_m=12.0, depth_m=10.0, entrance_edge="south"),
        corridor_width_m=1.2,
        rooms=[
            RoomProgram("entry", RoomUse.ENTRY, 6, min_width_m=1.2, needs_daylight=False,
                        adjacent_to=("living",)),
            RoomProgram("living", RoomUse.LIVING, 28,
                        adjacent_to=("kitchen", "entry")),
            RoomProgram("kitchen", RoomUse.KITCHEN, 12,
                        adjacent_to=("living", "dining")),
            RoomProgram("dining", RoomUse.DINING, 14,
                        adjacent_to=("kitchen",)),
            RoomProgram("bed_main", RoomUse.BEDROOM, 16),
            RoomProgram("bed_kid", RoomUse.BEDROOM, 11),
            RoomProgram("bath", RoomUse.BATHROOM, 6, min_width_m=1.5, needs_daylight=False),
            RoomProgram("study", RoomUse.STUDY, 10),
        ],
    )


def cafe() -> Program:
    return Program(
        building_type="cafe",
        site=Site(width_m=10.0, depth_m=14.0, entrance_edge="south"),
        corridor_width_m=0.0,  # open plan: seating is the circulation
        rooms=[
            RoomProgram("seating", RoomUse.CAFE_SEATING, 55,
                        adjacent_to=("counter",)),
            RoomProgram("counter", RoomUse.COUNTER, 14, min_width_m=1.8,
                        adjacent_to=("seating", "kitchen")),
            RoomProgram("kitchen", RoomUse.KITCHEN, 20,
                        adjacent_to=("counter", "storage")),
            RoomProgram("storage", RoomUse.STORAGE, 12, min_width_m=1.8,
                        needs_daylight=False),
            RoomProgram("wc", RoomUse.WC, 8, needs_daylight=False),
            RoomProgram("office", RoomUse.OFFICE, 11),
        ],
    )


def office() -> Program:
    """Small office, one storey: reception, open office, meeting room,
    pantry (tea point), WC, storage. Pantry/WC/storage are internal
    rooms; reception, open office and meeting need daylight."""
    return Program(
        building_type="small_office",
        site=Site(width_m=14.0, depth_m=10.0, entrance_edge="south"),
        corridor_width_m=1.2,
        rooms=[
            RoomProgram("reception", RoomUse.ENTRY, 12, min_width_m=1.8,
                        adjacent_to=("open_office", "meeting")),
            RoomProgram("open_office", RoomUse.OFFICE, 65,
                        adjacent_to=("meeting", "pantry")),
            RoomProgram("meeting", RoomUse.MEETING, 20,
                        adjacent_to=("reception",)),
            RoomProgram("pantry", RoomUse.PANTRY, 9, min_width_m=1.8,
                        needs_daylight=False,
                        adjacent_to=("open_office",)),
            RoomProgram("wc", RoomUse.WC, 8, min_width_m=1.8,
                        needs_daylight=False),
            RoomProgram("storage", RoomUse.STORAGE, 7, min_width_m=1.8,
                        needs_daylight=False),
        ],
    )


def office_two_floor() -> Program:
    """The same small office over two storeys. Public rooms (reception,
    meeting, pantry) on the ground floor; quieter open office, a
    private office and a second meeting room above. The stair core is
    explicit: 2.4 x 5.4 m dog-leg footprint on the east strip."""
    return Program(
        building_type="small_office",
        site=Site(width_m=14.0, depth_m=10.0, entrance_edge="south",
                  max_floors=2),
        corridor_width_m=0.0,  # landing + open office are circulation
        stair_core=StairCore(width_m=2.4, depth_m=5.4, anchor="east"),
        rooms=[
            RoomProgram("reception", RoomUse.ENTRY, 12, min_width_m=1.8,
                        floor=0, adjacent_to=("open_office", "meeting")),
            RoomProgram("open_office", RoomUse.OFFICE, 60, floor=0,
                        adjacent_to=("meeting", "pantry")),
            RoomProgram("meeting", RoomUse.MEETING, 22, floor=0,
                        adjacent_to=("reception",)),
            RoomProgram("pantry", RoomUse.PANTRY, 10, min_width_m=1.8,
                        needs_daylight=False, floor=0,
                        adjacent_to=("open_office",)),
            RoomProgram("wc_g", RoomUse.WC, 8, min_width_m=1.8,
                        needs_daylight=False, floor=0),
            RoomProgram("open_office_2", RoomUse.OFFICE, 65, floor=1,
                        adjacent_to=("meeting_2", "pantry_2")),
            RoomProgram("meeting_2", RoomUse.MEETING, 20, floor=1,
                        adjacent_to=("open_office_2",)),
            RoomProgram("private_office", RoomUse.OFFICE, 15, floor=1),
            RoomProgram("pantry_2", RoomUse.PANTRY, 8, min_width_m=1.8,
                        needs_daylight=False, floor=1,
                        adjacent_to=("open_office_2",)),
            RoomProgram("wc_1", RoomUse.WC, 8, min_width_m=1.8,
                        needs_daylight=False, floor=1),
        ],
    )
