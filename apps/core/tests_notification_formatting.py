from html import unescape
from unittest.mock import Mock, patch
import re

from django.test import SimpleTestCase

from .line import action_result, flex_message, notification_messages
from .notification_formatting import line_body_component, telegram_body_html
from .telegram import build_telegram_text


class NotificationHeadingTests(SimpleTestCase):
    message = (
        'ขออนุมัติจาก: คุณทดสอบ (COO)\n'
        'เลขที่ขอ: HO-69120002\n'
        'วัตถุประสงค์: ค่าเดินทาง <ด่วน> & ที่พัก\n'
        'ยอดขอเบิก: 2,000.00 บาท\n'
        'ประเภท: เบิกเงินสดย่อย (ออกเงินไปก่อน)\n'
        'รายการ:\n• ค่าเดินทาง: 2,000.00 บาท\n'
    )

    def test_telegram_bolds_labels_and_escapes_values_and_preserves_plain_text(self):
        html = telegram_body_html(self.message)
        for label in ('ขออนุมัติจาก:', 'เลขที่ขอ:', 'วัตถุประสงค์:', 'ยอดขอเบิก:', 'ประเภท:', 'รายการ:'):
            self.assertIn(f'<b>{label}</b>', html)
        self.assertIn('&lt;ด่วน&gt; &amp; ที่พัก', html)
        self.assertNotIn('<b>2,000.00 บาท', html)
        self.assertNotIn('<b>• ค่าเดินทาง:', html)
        self.assertEqual(unescape(re.sub(r'</?b>', '', html)), self.message)

    def test_user_markup_and_urls_cannot_become_telegram_formatting(self):
        message = 'ผู้ขอ: <b>ชื่อ</b>\nวัตถุประสงค์: <a href="https://evil.example">คลิก</a>\nhttps://example.com/path:a\nข้อความทั่วไป'
        html = telegram_body_html(message)
        self.assertNotIn('<a ', html)
        self.assertIn('&lt;b&gt;ชื่อ&lt;/b&gt;', html)
        self.assertIn('https://example.com/path:a', html)
        self.assertNotIn('<b>https:', html)

    def test_budget_and_settlement_labels_with_dates_are_bold_without_altering_amounts(self):
        message = ('ยอดขออนุมัติ Budget (แผนก HR): 200.00 บาท\n'
                   'ยอดใช้จริงรวม: 80.00 บาท\nรับเงินแล้ว: 100.00 บาท\nคืนเงินแล้ว: 20.00 บาท\n'
                   'ยอดใช้จริงสะสมของวันที่ขอเบิก (16/12/2026): 80.00 บาท')
        self.assertIn('<b>ยอดขออนุมัติ Budget (แผนก HR):</b> 200.00 บาท', telegram_body_html(message))
        component = line_body_component(message)
        self.assertEqual(''.join(span['text'] for span in component['contents']), message)
        self.assertEqual(sum(span['weight'] == 'bold' for span in component['contents']), 5)

    def test_line_has_real_bold_spans_not_html_and_keeps_all_lines(self):
        component = line_body_component(self.message)
        self.assertEqual(component['text'], self.message)
        self.assertEqual(''.join(span['text'] for span in component['contents']), self.message)
        bold = [span['text'] for span in component['contents'] if span['weight'] == 'bold']
        self.assertEqual(bold, ['ขออนุมัติจาก:', 'เลขที่ขอ:', 'วัตถุประสงค์:', 'ยอดขอเบิก:', 'ประเภท:', 'รายการ:'])
        self.assertNotIn('<b>', str(component))

    @patch('apps.core.telegram.public_base_url', return_value='https://pettycash.example')
    def test_telegram_outer_title_and_claim_link_stay_intact(self, base):
        html = build_telegram_text('รออนุมัติ', self.message, '/claims/24/')
        self.assertIn('<b>WA Petty Cash</b>', html)
        self.assertIn('<b>รออนุมัติ</b>', html)
        self.assertIn('<b>ยอดขอเบิก:</b> 2,000.00 บาท', html)
        self.assertIn('href="https://pettycash.example/claims/24/"', html)

    def test_line_approval_buttons_and_compact_content_are_preserved(self):
        actions = [{'type': 'postback', 'label': label, 'data': f'demo:{n}'}
                   for n, label in enumerate(('อนุมัติ', 'ไม่อนุมัติ', 'ส่งกลับแก้ไข'))]
        card = notification_messages('มีคำขอรอดำเนินการ', self.message, actions, compact=True)[0]
        body = card['contents']['body']['contents'][-1]
        self.assertIn('contents', body)
        self.assertEqual([item['action'] for item in card['contents']['footer']['contents']], actions)
        self.assertEqual(body['text'], self.message)

    def test_line_result_bolds_document_label_without_reintroducing_buttons(self):
        card = action_result(Mock(document_number='HO-69120002'), Mock(), 'อนุมัติคำขอเรียบร้อยแล้ว')
        body = card['contents']['body']['contents'][-1]
        self.assertEqual(body['contents'][0]['text'], 'คำขอ:')
        self.assertEqual(body['contents'][0]['weight'], 'bold')
        self.assertIn('ได้ทำการอนุมัติเรียบร้อยแล้ว', body['text'])
        self.assertNotIn('footer', card['contents'])

    def test_plain_empty_text_and_unknown_labels_stay_readable(self):
        self.assertEqual(line_body_component('')['text'], '-')
        self.assertNotIn('contents', line_body_component('ทดสอบสำเร็จ\nhttps://example.com'))
        self.assertEqual(telegram_body_html('ชื่ออิสระ: ข้อมูล'), 'ชื่ออิสระ: ข้อมูล')

    def test_long_structured_line_messages_keep_all_text_bold_headings_and_actions_only_last(self):
        message = self.message * 15
        actions = [{'type': 'postback', 'label': 'อนุมัติ', 'data': 'demo:approve'}]
        cards = notification_messages('รออนุมัติ', message, actions)
        self.assertGreater(len(cards), 1)
        self.assertTrue(all(card['type'] == 'flex' for card in cards))
        texts = [card['contents']['body']['contents'][-1] for card in cards]
        self.assertEqual(''.join(body['text'] for body in texts), message)
        self.assertTrue(all(len(body['text']) <= 1600 for body in texts))
        self.assertEqual(sum(span['weight'] == 'bold' for body in texts for span in body.get('contents', [])), 6 * 15)
        self.assertTrue(all('footer' not in card['contents'] for card in cards[:-1]))
        self.assertEqual(cards[-1]['contents']['footer']['contents'][0]['action'], actions[0])
