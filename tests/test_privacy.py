from awaaz.privacy import Vault


def test_numbers_are_hidden_and_restored():
    v = Vault()
    text, n = v.redact("मेरा आधार 9999 4105 7058 है और मोबाइल +91 98765-43210, पिन 261001, आमदनी 96000")
    assert n == 2
    assert "9999" not in text and "98765" not in text
    assert "[AADHAAR_1]" in text and "[MOBILE_1]" in text
    assert "261001" in text and "96000" in text  # short numbers stay
    assert v.restore("[AADHAAR_1]") == "999941057058"
    assert v.restore("[MOBILE_1]") == "9876543210"


def test_devanagari_digits_and_same_number_reuses_token():
    v = Vault()
    t1, _ = v.redact("मोबाइल ९८७६५४३२१०")
    t2, _ = v.redact("फिर से 9876543210")
    assert "[MOBILE_1]" in t1 and "[MOBILE_1]" in t2
    assert len(v.secrets) == 1


def test_mistyped_aadhaar_is_still_hidden():
    v = Vault()
    text, n = v.redact("aadhaar 9999 4105 7059")  # bad checksum
    assert n == 1 and "7059" not in text


def test_unknown_token_left_alone():
    assert Vault().restore("[MOBILE_9]") == "[MOBILE_9]"
