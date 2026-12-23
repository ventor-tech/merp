# Copyright 2020 VentorTech OU
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from odoo import _, models, fields
from odoo.exceptions import UserError

from PIL import Image


LOGOTYPE_W = 500
LOGOTYPE_H = 500


class Company(models.Model):
    _inherit = 'res.company'

    barcode_on_picking_document = fields.Boolean(
        string='Show Sales Order Barcode on Picking document',
        help='Showing a barcode of the related sales order on all printed picking documents',
    )

    force_lot_validation_on_inventory_adjustment = fields.Boolean(
        string='Force Lot Validation on Inventory Adjustment',
    )

    logotype_file = fields.Binary('Ventor Application Logo File', default=False)

    def _read_format(self, fnames, load='_classic_read'):
        rows = super()._read_format(fnames, load)
        if load != 'web' and 'logotype_file' in fnames:
            # Ventor Pro reads the company logo as base64. Web widgets need the native binary payload.
            for row in rows:
                if isinstance(row.get('logotype_file'), dict):
                    row['logotype_file'] = row['logotype_file']['content']
        return rows

    def _validate_logotype(self, vals):
        value = vals.get('logotype_file')
        if not value:
            return False

        self._check_empty_logotype_upload(value)
        try:
            if isinstance(value, bytes):
                value = value.decode('ascii')
            logotype = self._fields['logotype_file'].convert_to_cache(value, self)
            if not logotype:
                raise ValueError('Empty image')
            with logotype.open() as stream, Image.open(stream, formats=['PNG']) as image:
                width, height = image.size
                image.verify()
        except (OSError, SyntaxError, TypeError, ValueError, Image.DecompressionBombError) as error:
            raise self._invalid_logotype_error() from error

        if width < LOGOTYPE_W or height < LOGOTYPE_H:
            raise UserError(
                _("The logotype can't be less than {}x{} px.").format(LOGOTYPE_W, LOGOTYPE_H)
            )

        return logotype

    def _check_empty_logotype_upload(self, value):
        if isinstance(value, dict) and 'content' in value and not value['content']:
            raise self._invalid_logotype_error()

    def _invalid_logotype_error(self):
        return UserError(self.env._(
            'Apparently, the logotype is not a .png file'
            ' or the file was incorrectly converted to .png format'
        ))

    def write(self, vals):
        if vals.get('logotype_file'):
            vals = dict(vals, logotype_file=self._validate_logotype(vals))
        return super().write(vals)
