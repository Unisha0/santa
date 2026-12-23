from django.db import models


class Participant(models.Model):
    name = models.CharField(max_length=100, unique=True)
    # Empty until the person claims their name; after that only this email opens it.
    email = models.EmailField(blank=True, default='')
    # Who this person gives a gift to. Filled for everyone at once by the draw.
    gives_to = models.OneToOneField(
        'self', null=True, blank=True, on_delete=models.SET_NULL, related_name='gets_from'
    )

    # Off means taken out for now: not in the name list, the draw or anyone's reel.
    active = models.BooleanField(default=True)
    # When this person spun the reel. They get one spin; after that they only see the result.
    spun_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name
