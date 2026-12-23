from django.core.management.base import BaseCommand, CommandError

from game.draw import draw


class Command(BaseCommand):
    help = 'Draw names again. Everyone gets a new person, including anyone who already spun.'

    def handle(self, *args, **options):
        try:
            draw(force=True)
        except ValueError as e:
            raise CommandError(e)
        self.stdout.write(self.style.SUCCESS('Names drawn again. Nobody was shown the pairs.'))
