from kibun.task import create_task, create_task_result
from kibun import kibun_loop
import unittest
import asyncio


class LoopTest(unittest.IsolatedAsyncioTestCase):
    async def test_error_stops_loop_after_batch(self):
        finished = []

        async def executor(semaphore, task):
            async with semaphore:
                await asyncio.sleep(0.01)
                finished.append(task)
                return create_task_result(task, True)

        async def broken_executor(semaphore, task):
            raise AttributeError("Unexpected error")

        tasks = [create_task(executor, None) for _ in range(5)]
        tasks.append(create_task(broken_executor, None))

        with self.assertRaisesRegex(AttributeError, "Unexpected error"):
            await kibun_loop(tasks, semaphore_number=2)

        self.assertEqual(len(finished), 5)

    async def test_failed_task_is_retried_until_max_fails(self):
        runs = []

        async def executor(semaphore, task):
            runs.append(task)
            task.fails += 1
            return create_task_result(task, False)

        await kibun_loop([create_task(executor, None, max_fails=2)])

        self.assertEqual(len(runs), 3)

    async def test_cancel_stops_running_tasks(self):
        cancelled = []

        async def executor(semaphore, task):
            try:
                await asyncio.sleep(10)
            except asyncio.CancelledError:
                cancelled.append(task)
                raise

        loop = asyncio.create_task(
            kibun_loop([create_task(executor, None) for _ in range(3)])
        )

        await asyncio.sleep(0.01)
        loop.cancel()

        with self.assertRaises(asyncio.CancelledError):
            await loop

        self.assertEqual(len(cancelled), 3)
