from kibun.backend.aio.request import request_aio
from kibun.backend.ply.request import request_ply
from kibun.task import create_task
from kibun import constants
from unittest import mock
import unittest

GOOD_PAGE = b"<html><head></head><body>example.com</body></html>"
OTHER_SITE = b"<html><head></head><body>proxy login</body></html>"
NO_HEAD = b"example.com is not available"

BACKENDS = [
    ("kibun.backend.aio.request.make_request_aio", request_aio),
    ("kibun.backend.ply.request.make_request_ply", request_ply),
]


class RequestTest(unittest.IsolatedAsyncioTestCase):
    async def request(self, path, request, responses, **kwargs):
        self.processed = []

        async def parser(content):
            return content

        async def process(result):
            self.processed.append(result)

        task = create_task(None, None, parser, process, **kwargs)

        with mock.patch(path, side_effect=responses) as make_request:
            result = await request(None, "https://example.com/page", task)

        return result, make_request.call_count

    async def test_wrong_pages_are_limited(self):
        for path, request in BACKENDS:
            for page in [NO_HEAD, OTHER_SITE]:
                with self.subTest(path=path, page=page):
                    # Runs out of responses if request doesn't stop on its own
                    result, requests = await self.request(
                        path, request, [(page, None)] * 50, max_wrong_pages=5
                    )

                    self.assertEqual(requests, 5)
                    self.assertFalse(result.success)
                    self.assertEqual(result.status, constants.NETWORK_ERROR)
                    self.assertEqual(result.task.fails, 1)
                    self.assertEqual(self.processed, [])

    async def test_wrong_pages_are_not_attempts(self):
        responses = [(NO_HEAD, None)] * 10 + [(GOOD_PAGE, None)]

        for path, request in BACKENDS:
            with self.subTest(path=path):
                result, requests = await self.request(
                    path, request, responses, max_attempts=1
                )

                self.assertEqual(requests, 11)
                self.assertTrue(result.success)
                self.assertEqual(self.processed, [GOOD_PAGE])

    async def test_failed_requests_are_attempts(self):
        responses = [(None, constants.NETWORK_ERROR)] * 50

        for path, request in BACKENDS:
            with self.subTest(path=path):
                result, requests = await self.request(
                    path, request, responses, max_attempts=3
                )

                self.assertEqual(requests, 3)
                self.assertFalse(result.success)
