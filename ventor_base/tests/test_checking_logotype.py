# Copyright 2020 VentorTech OU
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from odoo.tests.common import TransactionCase
from odoo.tools.misc import file_path
from odoo.exceptions import UserError
import base64


class TestCheckingLogotype(TransactionCase):

    def test_upload_invalid_logo(self):
        img_path = file_path('ventor_base/static/test_logo/400_400.png')
        with open(img_path, 'rb') as image:
            img_content = base64.b64encode(image.read())
        with self.assertRaisesRegex(UserError, "The logotype can't be less than 500x500 px\\."):
            self.env.company.write({'logotype_file': img_content})

    def test_upload_valid_logo(self):
        img_path = file_path('ventor_base/static/test_logo/600_600.png')
        with open(img_path, 'rb') as image:
            img_content = base64.b64encode(image.read())
        self.env.company.write({'logotype_file': img_content})
        self.assertEqual(self.env.company.logotype_file.to_base64(), img_content.decode('ascii'))
        self.assertEqual(self.env.company.read(['logotype_file'])[0]['logotype_file'], img_content.decode('ascii'))
        self.assertEqual(
            self.env.company.search_read([('id', '=', self.env.company.id)], ['logotype_file'])[0]['logotype_file'],
            img_content.decode('ascii'),
        )
        web_value = self.env.company.web_read({'logotype_file': {}})[0]['logotype_file']
        self.assertEqual(web_value['size'], len(base64.b64decode(img_content)))

        self.env.company.logotype_file = False
        settings = self.env['res.config.settings'].create({
            'company_id': self.env.company.id,
            'logotype_file': {'filename': 'ventor.png', 'content': img_content.decode('ascii')},
        })
        self.assertEqual(settings.logotype_file.to_base64(), img_content.decode('ascii'))
        self.env.company.invalidate_recordset(['logotype_file'])
        self.assertEqual(self.env.company.logotype_file.to_base64(), img_content.decode('ascii'))

    def test_reject_corrupt_image_and_allow_clearing(self):
        with self.assertRaisesRegex(
            UserError,
            r'Apparently, the logotype is not a \.png file or the file was incorrectly converted to \.png format',
        ):
            self.env.company.write({'logotype_file': 'not an image'})
        self.env.company.write({'logotype_file': False})
        self.assertFalse(self.env.company.logotype_file)

    def test_empty_logo_upload_uses_the_original_validation_message(self):
        settings = self.env['res.config.settings']
        configuration = settings.create({'company_id': self.env.company.id})
        vals = {'logotype_file': {'filename': 'empty.png', 'content': ''}}
        message = r'Apparently, the logotype is not a \.png file or the file was incorrectly converted to \.png format'
        with self.assertRaisesRegex(UserError, message):
            self.env.company.write(vals)
        with self.assertRaisesRegex(UserError, message):
            settings.web_save(dict(vals, company_id=self.env.company.id), {})
        with self.assertRaisesRegex(UserError, message):
            configuration.web_save(vals, {})
