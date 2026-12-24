"""Two worked programs: a small house and a cafe."""
from .ir import Program, RoomProgram, RoomUse, Site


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
