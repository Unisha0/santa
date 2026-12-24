from django.contrib import admin, messages
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import path

from .draw import draw, put_back, remake, take_out
from .models import Participant


@admin.register(Participant)
class ParticipantAdmin(admin.ModelAdmin):
    # Who gives to whom is only on the separate "Show pairs" page, hidden until the host asks.
    change_list_template = 'admin/game/participant/change_list.html'
    fields = ['name', 'email', 'wish_1', 'wish_2', 'wish_3', 'likes', 'avoid', 'message']
    list_display = ['name', 'active', 'claimed', 'email', 'wish', 'drawn', 'spun']
    list_filter = ['active']
    search_fields = ['name', 'email']
    actions = ['take_out_for_now', 'put_back_in', 'clear_email', 'draw_again']

    def get_urls(self):
        return [
            path('pairs/', self.admin_site.admin_view(self.pairs_view), name='game_participant_pairs'),
        ] + super().get_urls()

    def pairs_view(self, request):
        """Every pair, for the host to prepare. Shown only after clicking, so it is not seen by accident."""
        if not request.user.is_superuser:
            return redirect('admin:index')
        if request.method == 'POST' and 'draw_now' in request.POST:
            try:
                drew = draw()
            except ValueError as e:
                self.message_user(request, str(e), messages.ERROR)
            else:
                self.message_user(request, 'Names drawn.' if drew else 'The names were already drawn.')
            return redirect('admin:game_participant_pairs')
        if request.method == 'POST' and 'remake' in request.POST:
            playing_ids = Participant.objects.filter(active=True)
            fixed = {}
            g, r = request.POST.get('fixed_giver'), request.POST.get('fixed_receiver')
            if g or r:
                if not (g and r):
                    self.message_user(request, 'Pick both people for the fixed pair, or neither.', messages.ERROR)
                    return redirect('admin:game_participant_pairs')
                fixed = {playing_ids.get(pk=g): playing_ids.get(pk=r)}
            try:
                respin = remake(fixed, keep_spun=request.POST.get('keep_spun') == 'on')
            except (ValueError, Participant.DoesNotExist) as e:
                self.message_user(request, str(e) or 'Someone in the fixed pair is not playing.', messages.ERROR)
            else:
                note = f" New spin for: {', '.join(respin)}." if respin else ' Nobody who spun lost their person.'
                self.message_user(request, 'Pairs made again.' + note)
            return redirect('admin:game_participant_pairs')
        playing = Participant.objects.filter(active=True).select_related('gives_to')
        context = {
            **self.admin_site.each_context(request),
            'title': 'Who gives to whom',
            'opts': self.model._meta,
            'show': request.method == 'POST' and 'show' in request.POST,
            'drawn': playing.filter(gives_to__isnull=False).exists(),
            'pairs': [p for p in playing if p.gives_to_id],
            'missing': [p for p in playing if not p.gives_to_id],
            'not_playing': Participant.objects.filter(active=False),
            'everyone': list(playing.order_by('name')),
            'spun_count': playing.filter(spun_at__isnull=False).count(),
        }
        return TemplateResponse(request, 'admin/game/participant/pairs.html', context)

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
