from django.contrib import admin

from .models import BlackoutDate, Event


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title", "organization", "start", "venue", "status")
    list_filter = ("status",)
    search_fields = ("title", "venue", "organization__name")


admin.site.register(BlackoutDate)
