from django import forms

from .models import Participant


class JoinForm(forms.Form):
    name = forms.ModelChoiceField(
        queryset=Participant.objects.filter(active=True),
        empty_label='Pick your name',
        label='Your name',
    )
    email = forms.EmailField(label='Your email')
