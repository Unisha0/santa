from django.contrib import admin, messages

from .draw import draw, put_back, take_out
from .models import Participant


@admin.register(Participant)
class ParticipantAdmin(admin.ModelAdmin):
    # The host plays too, so who gives to whom is never shown here.
    fields = ['name', 'email', 'wish_1', 'wish_2', 'wish_3', 'likes', 'avoid', 'message']
    list_display = ['name', 'active', 'claimed', 'email', 'wish', 'drawn', 'spun']
    list_filter = ['active']
    search_fields = ['name', 'email']
    actions = ['take_out_for_now', 'put_back_in', 'clear_email', 'draw_again']

    @admin.display(boolean=True, description='Name claimed')
    def claimed(self, obj):
        return bool(obj.email)

    @admin.display(boolean=True, description='Has a person drawn')
    def drawn(self, obj):
        return obj.gives_to_id is not None

    @admin.display(boolean=True, description='Has a wish')
    def wish(self, obj):
        return obj.has_wish

    @admin.display(boolean=True, description='Has spun')
    def spun(self, obj):
        return obj.spun_at is not None

    @admin.action(description='Take out for now (no full redraw)')
    def take_out_for_now(self, request, queryset):
        self._move(request, queryset, take_out, 'Taken out for now')

    @admin.action(description='Put back in (no full redraw)')
    def put_back_in(self, request, queryset):
        self._move(request, queryset, put_back, 'Put back in')

    def _move(self, request, queryset, fn, done):
        names, respins = [], 0
        for person in queryset:
            try:
                respins += fn(person)
            except ValueError as e:
                self.message_user(request, f'{person}: {e}', messages.ERROR)
                continue
            names.append(person.name)
        if names:
            note = f' {respins} santa had already spun and gets a new spin.' if respins else ''
            self.message_user(request, f"{done}: {', '.join(names)}. Everyone else keeps their person.{note}")

    @admin.action(description='Clear email (lets them claim their name again)')
    def clear_email(self, request, queryset):
        n = queryset.update(email='')
        self.message_user(request, f'Cleared the email of {n} people.')

    @admin.action(description='Draw names again for EVERYONE (whoever is selected)')
    def draw_again(self, request, queryset):
        try:
            draw(force=True)
        except ValueError as e:
            self.message_user(request, str(e), messages.ERROR)
            return
        self.message_user(request, 'Names drawn again for everyone. Everyone gets a new person and one new spin.')
