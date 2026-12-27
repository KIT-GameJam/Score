from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.db import connection, connections
from django.test import TestCase

from jams.models import Environment, Jam, User
from jams.services import register_game

DEV = Environment.DEVELOPMENT
PROD = Environment.PRODUCTION


class JamCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(
            username="owner", itch_id=100, itch_username="dev"
        )
        cls.other = User.objects.create_user(username="other", itch_id=200)
        cls.jam = Jam.objects.create(name="Winter")
        cls.game = register_game(cls.owner, cls.jam, "Flight")
        cls.second = register_game(cls.other, cls.jam, "Landing")
        cls.elsewhere = register_game(
            cls.owner, Jam.objects.create(name="Spring"), "Flight"
        )


def race(operation, *inputs):
    start = Barrier(len(inputs), timeout=10)

    def run(value):
        try:
            connection.ensure_connection()
            start.wait()
            return operation(value)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=len(inputs)) as pool:
        return list(pool.map(run, inputs))
