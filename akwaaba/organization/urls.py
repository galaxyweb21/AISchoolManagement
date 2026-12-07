from core.crud import crud_urls

from . import views

app_name = "organization"
urlpatterns = crud_urls(views.CFGS)
