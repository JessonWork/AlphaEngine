from harness.runtime.agent.llm_chat_session import (
    clear_llm_transcript,
    get_llm_transcript,
    set_llm_transcript,
)


def test_llm_transcript_trim():
    app = type("A", (), {"bot_data": {}})()
    cfg = {"llm_chat_max_history_pairs": 2}
    long_hist = []
    for i in range(10):
        long_hist.append({"role": "user", "content": f"u{i}"})
        long_hist.append({"role": "assistant", "content": f"a{i}"})
    set_llm_transcript(app, 1, long_hist, cfg)
    got = get_llm_transcript(app, 1, cfg)
    assert len(got) == 4
    assert got[0]["content"] == "u8"
    assert got[-1]["content"] == "a9"
    clear_llm_transcript(app, 1)
    assert get_llm_transcript(app, 1, cfg) == []
