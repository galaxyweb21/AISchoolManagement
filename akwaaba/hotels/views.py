from core.crud import Crud, kpi, register

from .models import Hotel, Room, RoomType


def room_kpis(request, qs):
    c = lambda s: qs.filter(status=s).count()
    return [kpi("Rooms", qs.count(), "bi-door-open"), kpi("Available", c("available"), "bi-check2-circle", "success"),
            kpi("Occupied", c("occupied"), "bi-person-fill", "primary"), kpi("Dirty / cleaning", c("dirty") + c("cleaning"), "bi-stars", "warning"),
            kpi("Maintenance", c("maintenance") + c("out_of_order"), "bi-tools", "danger")]


CFGS = [
    register(Crud(model=Hotel, slug="hotels", app="hotels", title="Hotel", plural="Hotels", icon="bi-buildings",
                  section="Rooms & Property", fields=["name", "city", "address", "phone", "email", "star_rating", "check_in_time", "check_out_time", "is_active"],
                  columns=["name", "city", "star_rating", "phone", "is_active"], search=["name", "city"], order_by="name")),
    register(Crud(model=RoomType, slug="room_types", app="hotels", title="Room type", plural="Room Types", icon="bi-grid-3x3-gap",
                  section="Rooms & Property", fields=["hotel", "name", "base_rate", "max_occupancy", "bed_type", "amenities", "description"],
                  columns=["name", "hotel", "base_rate", "max_occupancy", "bed_type"], search=["name", "bed_type"], filters=["hotel"],
                  select_related=["hotel"], order_by="hotel__name")),
    register(Crud(model=Room, slug="rooms", app="hotels", title="Room", plural="Rooms", icon="bi-door-closed",
                  section="Rooms & Property", fields=["hotel", "room_type", "number", "floor", "status", "notes"],
                  columns=["number", "hotel", "room_type", "floor", "status"], search=["number", "notes"],
                  filters=["status", "hotel", "room_type"], select_related=["hotel", "room_type"], order_by="number", kpis=room_kpis)),
]
