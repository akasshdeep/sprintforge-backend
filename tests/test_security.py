import unittest

from sprintforge.errors import UnauthorizedError
from sprintforge.security import create_token, decode_token, hash_password, verify_password


class SecurityTests(unittest.TestCase):
    def test_password_hash_round_trip(self):
        encoded = hash_password("CorrectHorse42")
        self.assertTrue(verify_password("CorrectHorse42", encoded))
        self.assertFalse(verify_password("wrong", encoded))
        self.assertNotIn("CorrectHorse42", encoded)

    def test_signed_token_round_trip_and_expiry(self):
        token = create_token("usr_1", "owner@example.com", "secret", 60, now=1_000)
        payload = decode_token(token, "secret", now=1_020)
        self.assertEqual(payload["sub"], "usr_1")
        with self.assertRaises(UnauthorizedError):
            decode_token(token, "secret", now=1_061)

    def test_tampered_token_is_rejected(self):
        token = create_token("usr_1", "owner@example.com", "secret", 60, now=1_000)
        with self.assertRaises(UnauthorizedError):
            decode_token(token[:-1] + ("A" if token[-1] != "A" else "B"), "secret", now=1_020)


if __name__ == "__main__":
    unittest.main()

