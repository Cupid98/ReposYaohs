"""体检业务 · 打印辅助（条码 SVG 生成，只读、不查库、不写库）。

用于体检指引单 / 登记单 / 证件上的 Code128 条码。条码内容为业务单号（如 TJ202612160001），
不承载身份证等敏感信息；端点仍走统一登录依赖。
"""
import io

from fastapi import APIRouter, Query
from fastapi.responses import Response

import barcode
from barcode.writer import SVGWriter

from app.core.exceptions import BizError

router = APIRouter(tags=["体检业务-打印辅助"])


@router.get("/barcode")
def barcode_svg(
    text: str = Query(..., min_length=1, max_length=64, description="条码内容（业务单号）"),
    code: str = Query("code128", description="条码类型：code128 / code39 / ean13 等"),
):
    code = (code or "code128").strip().lower()
    try:
        cls = barcode.get_barcode_class(code)
    except Exception:
        raise BizError(f"不支持的条码类型：{code}", status=400)

    buf = io.BytesIO()
    try:
        bc = cls(text, writer=SVGWriter())
        bc.write(
            buf,
            options={
                "module_width": 0.30,
                "module_height": 11.0,
                "quiet_zone": 2.0,
                "font_size": 10,
                "text_distance": 3.0,
                "write_text": True,
                "background": "white",
                "foreground": "#142019",
            },
        )
    except Exception as e:
        raise BizError(f"条码生成失败：{e}", status=400)

    return Response(content=buf.getvalue(), media_type="image/svg+xml; charset=utf-8")
