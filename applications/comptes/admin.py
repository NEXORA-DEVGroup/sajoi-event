from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User

CHAMPS_SAJOI = (
    "role",
    "telephone",
    "pays_residence",
    "ville_residence",
    "email_verifie",
    "telephone_verifie",
    "date_verification",
)


@admin.register(User)
class UtilisateurAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("SAJOI", {"fields": CHAMPS_SAJOI}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("SAJOI", {"fields": ("role", "telephone")}),)
    list_display = ("username", "email", "role", "email_verifie", "is_active")
    list_filter = UserAdmin.list_filter + ("role", "email_verifie")