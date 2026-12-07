from core.crud import crud_urls

from . import views

app_name = "inventory"
urlpatterns = crud_urls(views.CFGS)
