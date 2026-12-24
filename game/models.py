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
    # What this person would like, shown to their santa after the spin. Filled by the host.
    wish_1 = models.CharField('Wish 1', max_length=300, blank=True, default='')
    wish_2 = models.CharField('Wish 2', max_length=300, blank=True, default='')
    wish_3 = models.CharField('Wish 3', max_length=300, blank=True, default='')
    likes = models.TextField('If surprised, they like', blank=True, default='')
    avoid = models.CharField('Avoid', max_length=300, blank=True, default='')
    message = models.TextField('Message for their santa', blank=True, default='')
    # When this person spun the reel. They get one spin; after that they only see the result.
    spun_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    @property
    def wishes(self):
        return [w for w in (self.wish_1, self.wish_2, self.wish_3) if w.strip()]

    @property
    def has_wish(self):
        return bool(self.wishes or self.likes.strip() or self.avoid.strip() or self.message.strip())
