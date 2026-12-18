from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("menu/", views.menu_list, name="menu_list"),
    path("menu/add/", views.menu_create, name="menu_create"),
    path("menu/<int:pk>/edit/", views.menu_edit, name="menu_edit"),
    path("menu/<int:pk>/delete/", views.menu_delete, name="menu_delete"),
    path("tables/", views.table_list, name="table_list"),
    path("tables/add/", views.table_create, name="table_create"),
    path("tables/<int:pk>/edit/", views.table_edit, name="table_edit"),
    path("tables/<int:pk>/delete/", views.table_delete, name="table_delete"),
    path("orders/", views.order_list, name="order_list"),
    path("orders/create/", views.order_create, name="order_create"),
    path("orders/<int:pk>/", views.order_detail, name="order_detail"),
    path("orders/<int:pk>/items/add/", views.order_add_item, name="order_add_item"),
    path("orders/<int:pk>/items/<int:item_pk>/remove/", views.order_remove_item, name="order_remove_item"),
    path("orders/<int:pk>/status/", views.order_transition, name="order_transition"),
]
