from core.crud import crud_urls

from . import views

app_name = "audit"
urlpatterns = crud_urls(views.CFGS)
