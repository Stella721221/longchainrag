"""生成知识库样例 PDF：模拟电商商品说明书（中文，含保修/退换货/支付/物流等常见问答点）。

用法：python3 scripts/make_sample_pdf.py [输出路径]
依赖：reportlab（仅开发工具，非运行时依赖）
"""
import sys
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas

# reportlab 内置中文 CID 字体，无需字体文件
pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))

SECTIONS = [
    (
        "智能蓝牙耳机 X9 商品说明书",
        [
            "欢迎选购本店智能蓝牙耳机 X9。本商品支持蓝牙 5.4 连接，具备主动降噪、",
            "超长续航与 IPX5 防水能力，适用于通勤、运动、办公等多种场景。",
            "",
            "商品核心参数：",
            "1. 蓝牙版本：5.4，有效连接距离 10 米；",
            "2. 续航时间：单次充电可使用 8 小时，配合充电仓总续航 32 小时；",
            "3. 降噪能力：主动降噪深度 42dB，支持通透模式；",
            "4. 防水等级：IPX5，可防日常汗水和雨水飞溅；",
            "5. 充电接口：Type-C，支持快充，充电 10 分钟可使用 2 小时。",
        ],
    ),
    (
        "第二章 保修政策",
        [
            "本商品自购买之日起，整机保修期为一年。保修期内，非人为损坏的故障可享受",
            "免费维修或换新服务。保修范围包括：无法开机、无法连接蓝牙、扬声器无声、",
            "降噪功能失效、充电仓无法充电等质量问题。",
            "",
            "以下情况不在保修范围内：",
            "1. 人为损坏：进水、摔落、挤压导致的故障；",
            "2. 未经授权的拆解或改装；",
            "3. 电池等易损耗件的正常老化，电池单独保修期为六个月；",
            "4. 无法提供有效购买凭证的情况。",
            "",
            "保修申请方式：联系在线客服并提供订单号与故障视频，客服将在 24 小时内",
            "给出处理方案。寄修往返运费由本店承担。",
        ],
    ),
    (
        "第三章 退换货政策",
        [
            "本商品支持七天无理由退换货。自签收之日起 7 天内，商品未使用、包装完好、",
            "配件齐全的情况下可申请无理由退货，运费由买家承担。",
            "",
            "以下情况支持免费退换：",
            "1. 商品存在质量问题，如功能故障、外观瑕疵；",
            "2. 收到的商品与订单不符，如型号、颜色发错；",
            "3. 商品在运输过程中损坏。",
            "",
            "退款流程：申请退货后，商品退回仓库并验收合格，退款将在 1-3 个工作日内",
            "原路退回支付账户。换货商品将在验收后 48 小时内发出。",
        ],
    ),
    (
        "第四章 支付方式",
        [
            "本店支持以下支付方式：",
            "1. 支付宝：支持余额、花呗、信用卡支付；",
            "2. 微信支付：支持零钱与绑定银行卡；",
            "3. 银行卡快捷支付：支持主流银行储蓄卡与信用卡。",
            "",
            "订单支持使用平台优惠券、店铺优惠券与满减活动，优惠以订单提交页显示",
            "金额为准。发票可申请开具电子普通发票或增值税专用发票。",
        ],
    ),
    (
        "第五章 物流与配送",
        [
            "本店与顺丰速运、中通快递、圆通速递合作，默认下单后 24 小时内发货。",
            "全国大部分地区 2-4 天送达，偏远地区（新疆、西藏、内蒙古等）5-7 天送达。",
            "",
            "订单满 99 元包邮，未满 99 元收取 8 元基础运费。",
            "支持配送至海外吗？目前仅支持中国大陆地区配送，港澳台及海外地区暂不",
            "支持，敬请谅解。",
        ],
    ),
    (
        "第六章 常见问题",
        [
            "问：耳机无法连接手机怎么办？",
            "答：请先将耳机放入充电仓并合盖 10 秒，再取出长按触控区 5 秒进入配对模式，",
            "在手机蓝牙列表中选择 X9 进行连接。",
            "",
            "问：左右耳音量不一致怎么办？",
            "答：请在 APP 中检查声道平衡设置，或用棉签蘸取少量酒精清洁耳机出声孔。",
            "",
            "问：充电仓指示灯不亮怎么办？",
            "答：请更换充电线与充电器后再试。若仍不亮，请联系客服进行售后处理。",
        ],
    ),
]


def wrap_text(text: str, width: int = 42) -> list[str]:
    lines = []
    for para in text.split("\n"):
        while len(para) > width:
            lines.append(para[:width])
            para = para[width:]
        lines.append(para)
    return lines


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "data" / "sample" / "智能蓝牙耳机X9说明书.pdf"
    out.parent.mkdir(parents=True, exist_ok=True)

    pdf = canvas.Canvas(str(out), pagesize=A4)
    width, height = A4

    for title, paragraphs in SECTIONS:
        pdf.setFont("STSong-Light", 18)
        pdf.drawCentredString(width / 2, height - 60, title)
        pdf.setFont("STSong-Light", 12)
        y = height - 100
        for para in paragraphs:
            for line in wrap_text(para):
                if y < 60:
                    pdf.showPage()
                    pdf.setFont("STSong-Light", 12)
                    y = height - 60
                pdf.drawString(60, y, line)
                y -= 22
            y -= 6
        pdf.showPage()

    pdf.save()
    print(f"样例 PDF 已生成：{out}")


if __name__ == "__main__":
    main()
