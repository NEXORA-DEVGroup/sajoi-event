from django.contrib import admin
from django.contrib.auth.admin import GroupAdmin, UserAdmin
from django.contrib.auth.models import Group
from unfold.admin import ModelAdmin
from unfold.forms import AdminPasswordChangeForm, UserChangeForm, UserCreationForm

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
class UtilisateurAdmin(UserAdmin, ModelAdmin):
    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm
    fieldsets = UserAdmin.fieldsets + (("SAJOI", {"fields": CHAMPS_SAJOI}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("SAJOI", {"fields": ("role", "telephone")}),)
    list_display = ("username", "email", "role", "email_verifie", "is_active")
    list_filter = UserAdmin.list_filter + ("role", "email_verifie")


# Les groupes reprennent le même habillage que le reste de l'administration.
admin.site.unregister(Group)


@admin.register(Group)
class GroupeAdmin(GroupAdmin, ModelAdmin):
    pass
