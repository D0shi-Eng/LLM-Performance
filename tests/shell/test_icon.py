from llmperf.shell.icon import draw_icon, write_ico


def test_icon_has_transparent_corners_and_opaque_center():
    image = draw_icon(256)
    assert image.size == (256, 256)
    assert image.mode == "RGBA"
    assert image.getpixel((2, 2))[3] == 0
    assert image.getpixel((128, 128))[3] == 255


def test_icon_scales_to_tray_size():
    assert draw_icon(64).size == (64, 64)


def test_write_ico_contains_all_windows_sizes(tmp_path):
    from PIL import Image

    path = write_ico(tmp_path / "app.ico")
    with Image.open(path) as ico:
        assert {(16, 16), (32, 32), (48, 48), (256, 256)} <= set(ico.info["sizes"])
