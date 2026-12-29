import unittest, tempfile, sys, os, shutil, json, copy
from pathlib import Path
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE), str(BASE / "skills/shopee-global-product-uploader/scripts")]
from examples.demo import fixture, write
import listing as l, transport as t, install
from validate_collection import validate


class Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name) / "10001"
        fixture(cls.root)
        cls.plan = l.prepare(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.path = Path(self.d.name) / "state.json"
        self.server = l.Simulator()

    def runjob(self, client=None):
        return l.execute(self.root, self.plan, client or self.server, self.path)

    def test_resume(self):
        self.runjob()
        self.runjob()
        for op in ("add_global_item", "init_tier_variation"):
            self.assertEqual(self.server.calls.count(op), 1)
        self.assertEqual(self.server.calls.count("upload_image"), 13)

    def test_timeout(self):
        def timeout(m, op, p):
            result = self.server(m, op, p)
            if op == "add_global_item":
                raise TimeoutError()
            return result

        with self.assertRaises(TimeoutError):
            self.runjob(timeout)
        with self.assertRaises(ValueError):
            self.runjob()
        self.assertEqual(self.server.calls.count("add_global_item"), 1)

    def test_read_retry(self):
        calls = []

        def transient(m, op, p):
            calls.append(op)
            if len(calls) < 3:
                raise TimeoutError()
            return self.server(m, op, p)

        self.runjob(transient)
        self.assertEqual(len(calls), len(self.server.calls) + 2)

    def test_model_timeout(self):
        def timeout(m, op, p):
            result = self.server(m, op, p)
            if op == "init_tier_variation":
                raise TimeoutError()
            return result

        with self.assertRaises(TimeoutError):
            self.runjob(timeout)
        self.runjob()
        self.assertEqual(self.server.calls.count("init_tier_variation"), 1)

    def test_partial_upload(self):
        def fail(m, op, p):
            if self.server.calls.count("upload_image") == 2:
                raise TimeoutError()
            return self.server(m, op, p)

        with self.assertRaises(TimeoutError):
            self.runjob(fail)
        self.assertEqual(len(l.read(self.path)["images"]), 2)
        with self.assertRaises(ValueError):
            self.runjob()
        self.assertNotIn("add_global_item", self.server.calls)

    def test_duplicate(self):
        self.server.item = dict(global_item_id=1, global_item_sku=self.root.name)
        with self.assertRaises(ValueError):
            self.runjob()
        self.assertNotIn("upload_image", self.server.calls)

    def test_bad_readback(self):
        self.runjob()
        self.server.models = []
        with self.assertRaises(ValueError):
            self.runjob()

    def test_demo_refused(self):
        with self.assertRaises(ValueError):
            l.authorize(self.root, self.plan, l.digest(self.plan))

    def test_account(self):
        with patch.dict(os.environ, {"SHOPEE_MERCHANT_ID": "2"}):
            with self.assertRaises(ValueError):
                t.direct(3, "add_global_item", {})
            with self.assertRaises(ValueError):
                t.direct(2, "create_publish_task", {})

    def test_expired(self):
        write(self.path, dict(merchant_id=1, expires_at=1))
        with patch.dict(
            os.environ, {"SHOPEE_MERCHANT_ID": "1", "SHOPEE_TOKEN_FILE": str(self.path)}
        ):
            with self.assertRaises(ValueError):
                t.token()

    def test_price(self):
        p = self.plan["config"]["pricing"]
        self.assertEqual(l.price(6, 125, p), 23.48)
        for field in ("cny_per_unit", "discount"):
            with self.assertRaises(ValueError):
                l.price(6, 125, dict(p, **{field: 0}))

    def test_install(self):
        d = self.path.parent / "skills"
        install.install(d)
        with self.assertRaises(FileExistsError):
            install.install(d)
        self.assertEqual(len(list(d.glob("*/SKILL.md"))), 3)

    def test_scan(self):
        root = self.path.parent / "10001"
        shutil.copytree(self.root, root)
        f = root / "采集证据/source_scan_002.json"
        data = l.read(f)
        for field in ("full_scroll", "reached_region_end"):
            v = copy.deepcopy(data)
            v["scan_evidence"][field] = False
            write(f, v)
            self.assertTrue(validate(root)[0])
        data["sku_snapshot"].reverse()
        write(f, data)
        self.assertTrue(validate(root)[0])

    def test_tamper(self):
        root = self.path.parent / "10001"
        shutil.copytree(self.root, root)
        for f in (
            "英文标题.txt",
            self.plan["groups"]["sku"][0],
            "工作文件/asset_audit_receipt.json",
        ):
            p = root / f
            old = p.read_bytes()
            p.write_bytes(b"{}")
            with self.assertRaises((ValueError, KeyError, OSError)):
                l.prepare(root)
            p.write_bytes(old)

    def test_single_sku(self):
        root = self.path.parent / "10002"
        fixture(root, 1)
        cfg = l.read(root / "listing.json")
        cfg["weights"] = cfg["weights"][:1]
        write(root / "listing.json", cfg)
        self.assertEqual(l.execute(root, l.prepare(root), self.server, self.path), 1)

    def test_inputs(self):
        root = self.path.parent / "10001"
        shutil.copytree(self.root, root)
        for key in ("currency_evidence", "category_evidence"):
            write(root / "listing.json", dict(self.plan["config"], **{key: ""}))
            with self.assertRaises(ValueError):
                l.prepare(root)

    def test_wrong_approval(self):
        root = self.path.parent / "10001"
        shutil.copytree(self.root, root)
        write(root / "IMAGE_SET_APPROVED", dict(status="IMAGE_SET_APPROVED"))
        with self.assertRaises(ValueError):
            l.prepare(root)

    def test_signed_transport(self):
        with patch.dict(
            os.environ,
            {
                "SHOPEE_MERCHANT_ID": "1",
                "SHOPEE_PARTNER_KEY": "fixture",
                "SHOPEE_PARTNER_ID": "5",
            },
        ), patch.object(t, "token", return_value="fixture"), patch.object(
            t, "send", return_value={"response": {"ok": True}}
        ) as send:
            self.assertTrue(t.direct(1, "get_category", {})["ok"])
            path, params, method, body, kind = send.call_args.args
            self.assertEqual(
                (path, method, params["merchant_id"]),
                ("/api/v2/global_product/get_category", "GET", 1),
            )
            self.assertEqual(len(params["sign"]), 64)
            with self.assertRaises(ValueError):
                t.direct(1, "get_category", dict(merchant_id=3))

    def test_ssh(self):
        with patch.dict(os.environ, {"SHOPEE_CONNECTION_MODE": "vps"}), patch.object(
            t.subprocess, "run"
        ) as ssh:
            ssh.return_value.stdout = b'{"mock":true}'
            self.assertTrue(t.api(1, "get_category", {})["mock"])
            self.assertIn("-oStrictHostKeyChecking=yes", ssh.call_args.args[0])

    def test_permission_denied(self):
        def denied(mid, op, p):
            raise PermissionError()

        with self.assertRaises(PermissionError):
            self.runjob(denied)
        self.assertFalse(self.path.exists())

    def test_model_option_image_readback(self):
        self.runjob()
        self.server.tiers[0]["option_list"].reverse()
        with self.assertRaisesRegex(ValueError, "SKU options"):
            self.runjob()
        self.assertNotIn("structural_readback", l.read(self.path))

    def test_bad_detail_shape(self):
        from PIL import Image
        from validate_delivery import validate_delivery

        root = self.path.parent / "10001"
        shutil.copytree(self.root, root)
        f = root / self.plan["groups"]["detail"][0]
        Image.new("RGB", (900, 900)).save(f)
        self.assertTrue(validate_delivery(root))

    def test_stale_scan(self):
        import subprocess

        root = self.path.parent / "10001"
        shutil.copytree(self.root, root)
        scan = root / "采集证据/source_scan_002.json"
        write(scan, dict(l.read(scan), revision=2))
        result = subprocess.run(
            [
                sys.executable,
                str(
                    BASE
                    / "skills/shopee-material-collector/scripts/validate_collection.py"
                ),
                str(root),
            ],
            capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"stale", result.stdout)

    def test_missing_inputs(self):
        import subprocess

        result = subprocess.run(
            [
                sys.executable,
                str(BASE / "skills/shopee-material-collector/scripts/seal.py"),
                str(self.path),
            ],
            capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn(b"Traceback", result.stderr)
        self.assertIn(b"directory missing", result.stderr)

    def test_invalid_ready(self):
        root = self.path.parent / "10001"
        shutil.copytree(self.root, root)
        write(root / "COLLECTED_READY", [])
        self.assertTrue(l.validate(root)[0])

    def test_invalid_token_diagnostic(self):
        import subprocess

        write(self.path, {})
        result = subprocess.run(
            [
                sys.executable,
                str(BASE / "doctor.py"),
                "--live-config",
                "--skill",
                "shopee-global-product-uploader",
            ],
            capture_output=True,
            env=dict(
                os.environ,
                SHOPEE_TOKEN_FILE=str(self.path),
                SHOPEE_CONNECTION_MODE="direct",
                SHOPEE_MERCHANT_ID="1",
                SHOPEE_PARTNER_ID="1",
                SHOPEE_PARTNER_KEY="test",
            ),
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"Invalid token", result.stderr)

    def test_unsealed_entrypoints(self):
        import subprocess

        root = self.path.parent / "10001"
        shutil.copytree(self.root, root)
        (root / "COLLECTED_READY").unlink()
        scripts = BASE / "skills/shopee-english-image-builder/scripts"
        for tool, args in [
            ("validate_collection", []),
            ("build_source_comparisons", ["--check"]),
            ("build_source_comparisons", []),
            ("approve_image_set", ["--mark-approved"]),
        ]:
            r = subprocess.run(
                [sys.executable, str(scripts / (tool + ".py")), str(root), *args],
                capture_output=True,
            )
            self.assertNotEqual(r.returncode, 0, tool)
            self.assertIn(b"COLLECTED_READY", r.stdout + r.stderr)
            self.assertNotIn(b"Traceback", r.stdout + r.stderr)

    def test_corrupt_media_message(self):
        import subprocess

        root = self.path.parent / "10001"
        shutil.copytree(self.root, root)
        (root / self.plan["groups"]["main"][0]).write_bytes(b"broken")
        r = subprocess.run(
            [
                sys.executable,
                str(BASE / "skills/shopee-global-product-uploader/scripts/listing.py"),
                str(root),
                "--simulate",
            ],
            capture_output=True,
        )
        self.assertNotEqual(r.returncode, 0)
        self.assertNotIn(b"Traceback", r.stdout + r.stderr)
        self.assertIn(b"MAIN-01", r.stdout + r.stderr)
        self.assertNotIn(b"usage:", r.stdout + r.stderr)
