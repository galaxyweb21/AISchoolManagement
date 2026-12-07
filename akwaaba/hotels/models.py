from django.db import models

from core.models import TenantModel


class Hotel(TenantModel):
    name = models.CharField(max_length=150)
    city = models.CharField(max_length=80, blank=True)
    address = models.CharField(max_length=255, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    star_rating = models.PositiveSmallIntegerField(choices=[(i, f"{i} ★") for i in range(1, 6)], default=4)
    check_in_time = models.TimeField(default="14:00")
    check_out_time = models.TimeField(default="11:00")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class RoomType(TenantModel):
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name="room_types")
    name = models.CharField(max_length=100)
    base_rate = models.DecimalField(max_digits=10, decimal_places=2)
    max_occupancy = models.PositiveSmallIntegerField(default=2)
    bed_type = models.CharField(max_length=60, blank=True)
    amenities = models.CharField(max_length=255, blank=True, help_text="Comma separated")
    description = models.TextField(blank=True)

    class Meta:
        ordering = ["hotel", "base_rate"]

    def __str__(self):
        return f"{self.name} · {self.hotel}"


class Room(TenantModel):
    STATUS = [("available", "Available"), ("occupied", "Occupied"), ("dirty", "Dirty"), ("cleaning", "Cleaning"),
              ("maintenance", "Maintenance"), ("out_of_order", "Out of order")]
    hotel = models.ForeignKey(Hotel, on_delete=models.CASCADE, related_name="rooms")
    room_type = models.ForeignKey(RoomType, on_delete=models.PROTECT, related_name="rooms")
    number = models.CharField(max_length=10)
    floor = models.PositiveSmallIntegerField(default=1)
    status = models.CharField(max_length=20, choices=STATUS, default="available")
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["hotel", "number"]
        unique_together = [("hotel", "number")]

    def __str__(self):
        return f"Room {self.number}"
