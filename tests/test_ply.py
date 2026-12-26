from playwright._impl._errors import TimeoutError as PlyTimeoutError
from playwright._impl._errors import Error as PlyError
from kibun.backend.ply.utils import make_request_ply
from kibun import constants
from unittest import mock
import unittest


def create_context(goto, close=None):
    page = mock.Mock(goto=mock.AsyncMock(**goto), close=mock.AsyncMock())
    page.close.side_effect = close
    return mock.Mock(new_page=mock.AsyncMock(return_value=page)), page


class PlyRequestTest(unittest.IsolatedAsyncioTestCase):
    async def test_page_is_always_closed(self):
        response = mock.Mock(status=200, body=mock.AsyncMock(return_value=b"x"))

        for goto, expected in [
            ({"return_value": response}, (b"x", None)),
            (
                {"side_effect": PlyTimeoutError("Timeout")},
                (None, constants.NETWORK_ERROR),
            ),
        ]:
            for close in [None, PlyError("Browser is gone")]:
                with self.subTest(goto=goto, close=close):
                    context, page = create_context(goto, close)

                    result = await make_request_ply(context, "test")

                    self.assertEqual(result, expected)
                    page.close.assert_awaited_once()

    async def test_page_failed_to_open(self):
        context = mock.Mock(
            new_page=mock.AsyncMock(side_effect=PlyError("Browser is gone"))
        )

        result = await make_request_ply(context, "test")

        self.assertEqual(result, (None, constants.NETWORK_ERROR))
