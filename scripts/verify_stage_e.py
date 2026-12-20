"""Kiểm tra nhanh OTA Agent: lý do hoàn vé đúng và đổi mã PNR giữa phiên chat. Chạy: python scripts/verify_stage_e.py"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.agent.dialogue_state import AgentTurnResponse, OTADialogueState  # noqa: E402
from src.agent.planner import OTAAgent  # noqa: E402


def main() -> None:
    agent = OTAAgent()

    def chat(*messages: str) -> tuple[OTADialogueState, AgentTurnResponse]:
        state = OTADialogueState()
        return state, [agent.step(state, m) for m in messages][-1]

    # Tiêu đề "ngoại lệ chậm chuyến" chỉ dùng khi chuyến thật sự chậm từ 5 giờ
    assert "ngoại lệ chậm" not in chat("Tôi muốn hoàn vé mã VJ123A")[1].response_text
    for code in ("VJ123A", "SPA888"):
        assert "ngoại lệ chậm" in chat(f"Chuyến bay mã {code} bị chậm 6 giờ, tôi yêu cầu hoàn vé")[1].response_text

    # Đổi sang mã khác: dùng đúng vé mới, không giữ hạng vé, giờ bay, giờ chậm của vé cũ
    state, resp = chat("Chuyến bay mã VJ123A bị chậm 6 giờ, tôi yêu cầu hoàn vé", "Cho tôi hoàn vé mã SPA888")
    assert resp.guardrail.status == "BLOCKED" and state.airline.value == "sun_phuquoc_airways"
    assert (state.hours_before_departure, state.flight_delayed_hours) == (96.0, None)
    assert chat("Tôi muốn hoàn vé mã VJ123A", "Cho tôi hoàn vé mã VJ888X")[1].needs_clarification  # mã không tồn tại

    # Mã vé thắng hạng vé khách tự khai; thông tin nói trước khi đưa mã vẫn được giữ
    assert chat("Tôi có vé Sun PhuQuoc hạng Business, muốn hoàn vé", "Hoàn vé mã SPA888")[1].guardrail.status == "BLOCKED"
    assert chat("Tôi muốn hoàn vé vì chuyến bị chậm 6 tiếng", "Mã SPA888")[1].guardrail.allowed
    print("OK: OTA Agent qua hết các kiểm tra.")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
