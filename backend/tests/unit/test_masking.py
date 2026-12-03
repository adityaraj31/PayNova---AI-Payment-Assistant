from app.core.masking import mask_upi_id


def test_mask_upi():
    assert mask_upi_id("sharmastore@upi") == "sha***@upi"
    assert mask_upi_id("ab@upi") == "a***@upi"
    assert mask_upi_id(None) is None
