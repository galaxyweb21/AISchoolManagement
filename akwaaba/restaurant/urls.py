from django.urls import path

from core.crud import crud_urls

from . import views

app_name = "restaurant"
urlpatterns = [u for u in crud_urls(views.CFGS) if u.name != "orders_list"] + [
    path("orders/", views.orders_board, name="orders_list"),
    path("pos/", views.pos, name="pos"),
    path("pos/submit/", views.pos_submit, name="pos_submit"),
    path("orders/<int:pk>/", views.order_detail, name="order_detail"),
    path("orders/<int:pk>/advance/", views.advance, name="advance"),
    path("orders/<int:pk>/bill/", views.bill_order, name="bill_order"),
]
