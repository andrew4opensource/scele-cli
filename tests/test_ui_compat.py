from scele import models
from scele.mcp import NEVER


def test_html_fields_stay_out_of_cli_output():
    post = models.Post(id="1", author="a", created="", subject="s", body="b", body_html="<p>b</p>")
    assert "body_html" not in post.to_dict()
    assert post.to_dict(html=True)["body_html"] == "<p>b</p>"
    digest = models.Digest(window_days=1, unread_notifications=[
        models.Notification(id="1", subject="s", text_html="<p>x</p>")])
    assert "text_html" not in digest.to_dict()["unread_notifications"][0]
    section = models.Section(name="n", summary="s", summary_html="<p>s</p>")
    assert list(section.to_dict()) == ["name", "summary", "activities"]


def test_ui_is_not_an_mcp_tool():
    assert "ui" in NEVER
