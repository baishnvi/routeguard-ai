from django.urls import path

from planning import views

urlpatterns = [
    path("health/", views.HealthView.as_view()),
    path("geocode/", views.GeocodeView.as_view()),
    path("routes/plan/", views.PlanView.as_view()),
    path("routes/<uuid:route_id>/", views.RouteView.as_view()),
    path("routes/<uuid:route_id>/checkpoints/", views.CheckpointsView.as_view()),
    path("routes/<uuid:route_id>/forecast/", views.ForecastView.as_view()),
]
