"""Presentation-only headings shared by Telegram HTML and LINE Flex spans."""
from html import escape


FIELD_HEADINGS = frozenset({
    'เลขที่', 'เลขที่ขอ', 'คำขอ', 'ผู้ขอ', 'ขออนุมัติจาก', 'ผู้ดำเนินการ',
    'สถานที่', 'ประเภท', 'วัตถุประสงค์', 'สถานะ', 'สถานะปัจจุบัน',
    'ผ่านการอนุมัติแล้ว', 'ผ่านแล้ว', 'ค่าใช้จ่ายของเดือน',
    'ยอดขอเบิก', 'ยอดใช้จริง', 'ยอดใช้จริงรวม', 'ยอดเบิกตามคำขอ', 'ยอดจ่ายรวม',
    'รับเงินแล้ว', 'รับเงินแล้วรวม', 'จ่ายเงินแล้วรวม', 'จ่ายเพิ่มแล้ว',
    'ต้องจ่ายเพิ่ม', 'ต้องคืนเงิน', 'คืนเงินแล้ว', 'เงินทอนคืน',
    'ส่วนต่างที่ขอเพิ่ม', 'ส่วนต่างที่ไม่พบประวัติจ่าย',
    'ยอดสะสมใช้อนุมัติ รวมคำขอนี้', 'ยอดสะสมสำหรับอนุมัติ รวมคำขอนี้',
    'รวมตามรายละเอียดที่บันทึก', 'รวมตามรายละเอียดล่าสุด',
    'รายการ', 'รายการใช้จริง',
    'รายละเอียดที่ใช้อนุมัติ (รวมค้างจ่ายข้ามวัน บันทึก ณ ยื่น)',
    'รายละเอียดใบก่อนในวันเดียวกัน (ข้อมูลล่าสุด)',
})
DATED_HEADINGS = (
    'ยอดขออนุมัติ Budget (แผนก ', 'ยอดใช้จริงสะสมของวันที่ขอเบิก (',
    'ยอดขอสะสมหลังแก้ยอด (', 'ยอดขอสะสม ณ ยื่นคำขอ (', 'ยอดสะสม ณ ยื่นคำขอ (',
)


def heading_parts(message):
    """Keep every character; style only recognized labels at the start of a line."""
    for line in message.splitlines(keepends=True):
        label, colon, value = line.partition(':')
        if colon and (label.strip() in FIELD_HEADINGS or label.strip().startswith(DATED_HEADINGS)):
            yield label + colon, True
            if value:
                yield value, False
        else:
            yield line, False


def telegram_body_html(message):
    return ''.join(f'<b>{escape(text)}</b>' if bold else escape(text)
                   for text, bold in heading_parts(message))


def line_body_component(message):
    text = message or '-'
    component = {'type': 'text', 'text': text, 'wrap': True, 'size': 'sm', 'color': '#253650'}
    spans = []
    has_heading = False
    for part, bold in heading_parts(text):
        has_heading |= bold
        if spans and not bold and spans[-1].get('weight') == 'regular':
            spans[-1]['text'] += part
        else:
            spans.append({'type': 'span', 'text': part, 'weight': 'bold' if bold else 'regular'})
    if has_heading:
        # LINE renders contents; text retains the same plain fallback/description.
        component['contents'] = spans
    return component


def message_chunks(message, limit=1600):
    """Preserve lines and text while keeping each rich LINE card compact."""
    chunks, current = [], ''
    for line in message.splitlines(keepends=True):
        if current and len(current) + len(line) > limit:
            chunks.append(current)
            current = ''
        while len(line) > limit:
            chunks.append(line[:limit])
            line = line[limit:]
        current += line
    if current:
        chunks.append(current)
    return chunks or ['']
