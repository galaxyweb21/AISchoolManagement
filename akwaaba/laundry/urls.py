from django.urls import path

from core.crud import crud_urls

from . import views

app_name = "laundry"
urlpatterns = crud_urls(views.CFGS) + [path("orders/<int:pk>/advance/", views.advance, name="advance"), path("orders/<int:pk>/bill/", views.bill, name="bill")]
