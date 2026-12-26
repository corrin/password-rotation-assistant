"""Helper contract tests. No account, browser session or live service is used."""
from contextlib import nullcontext
from copy import deepcopy
from types import SimpleNamespace as Obj
from unittest import IsolatedAsyncioTestCase
import rotation_host as host


class ChangeContract(IsolatedAsyncioTestCase):
    def setUp(self):
        self.attempt = Obj(operation=lambda name: nullcontext())
        self.old = host.generate_password(self.attempt)
        self.item = Obj(id="entry", vault_id="vault", category=host.ItemCategory.LOGIN,
                        title="Test", version=1, updated_at=host.datetime.now(host.timezone.utc),
                        fields=[Obj(id="username", value="test@example.invalid", title="Username"),
                                Obj(id="password", value=self.old, title="Password")],
                        websites=[Obj(url="https://account.adobe.com/", autofill_behavior=None)])
        self.staged = {}

    async def get(self, vault, item):
        return deepcopy(self.item)

    async def put(self, item):
        item.version += 1
        self.item = deepcopy(item)
        return item

    async def request(self, action, **kwargs):
        data = dict(vault="vault", id="entry", token="attempt", site="adobe.com",
                    action=action, user="test@example.invalid")
        return await host.change_login(Obj(items=self), data | kwargs, self.staged, {}, self.attempt)

    async def test_separate_steps(self):
        first = await self.request("verify_current")
        self.assertEqual(set(first), {"current"})
        self.assertTrue(first["current"] == self.old)
        second = await self.request("prepare")
        self.assertEqual(set(second), {"replacement"})
        self.assertTrue(self.item.fields[1].value == self.old)
        self.assertEqual(self.item.fields[-1].title, host.ADOBE_PENDING)
        self.assertTrue(self.item.fields[-1].value == second["replacement"] != self.old)
        with self.assertRaisesRegex(ValueError, "pending"):
            await self.request("prepare")
        with self.assertRaisesRegex(ValueError, "conflict"):
            await self.request("commit", token="other")
        await self.request("commit")
        self.assertEqual(len(self.item.fields), 2)
        self.assertTrue(self.item.fields[1].value == second["replacement"])
        with self.assertRaisesRegex(ValueError, "conflict"):
            await self.request("commit")

    async def test_no_wrong_account_or_stale_write(self):
        with self.assertRaisesRegex(ValueError, "identity"):
            await self.request("verify_current", user="different@example.invalid")
        with self.assertRaisesRegex(ValueError, "conflict"):
            await self.request("prepare")
        await self.request("verify_current")
        self.item.version += 1
        with self.assertRaisesRegex(ValueError, "conflict"):
            await self.request("prepare")
        self.assertTrue(self.item.fields[1].value == self.old)
        self.item.websites[0].url="https://account.adobe.com.example.org"
        with self.assertRaisesRegex(ValueError, "site"):
            await self.request("verify_current")
