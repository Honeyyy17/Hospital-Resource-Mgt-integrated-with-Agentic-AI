from mediflow_shared.triage import DISCLAIMER, score_symptoms


def test_mild_symptoms_return_low_or_moderate_acuity():
    res = score_symptoms("mild cough and sore throat", duration="2 days")
    assert 0 <= res["acuity_score"] < 50
    assert res["level"] in ("LOW", "MODERATE")
    assert res["emergency_guidance"] is False
    assert res["disclaimer"] == DISCLAIMER


def test_red_flag_chest_pain_and_breathing_triggers_emergency():
    res = score_symptoms("chest pain and difficulty breathing", duration="sudden")
    assert res["acuity_score"] >= 75
    assert res["level"] == "EMERGENCY"
    assert res["emergency_guidance"] is True
    assert res["recommended_department"] == "EMERGENCY"
    codes = {i["code"] for i in res["indicators"]}
    assert "L4_CHEST_PAIN" in codes
    assert "L4_DIFFICULTY_BREATHING" in codes


def test_context_modifiers_increase_score():
    base = score_symptoms("fever")
    with_ctx = score_symptoms("fever", context="immunocompromised pregnant")
    assert with_ctx["acuity_score"] > base["acuity_score"]


def test_risk_levels_1_to_5_for_normal_checking_and_accident():
    normal = score_symptoms("normal checking")
    assert normal["risk_level"] == 1
    assert normal["emergency_guidance"] is False

    accident = score_symptoms("accident with chest pain")
    assert accident["risk_level"] == 5
    assert accident["emergency_guidance"] is True

    assert score_symptoms("cardiac arrest")["risk_level"] == 5
    assert score_symptoms("suspected sepsis")["risk_level"] == 4
    assert score_symptoms("persistent fever")["risk_level"] == 3
    assert score_symptoms("mild fever")["risk_level"] == 2
    assert score_symptoms("prescription renewal")["risk_level"] == 1
