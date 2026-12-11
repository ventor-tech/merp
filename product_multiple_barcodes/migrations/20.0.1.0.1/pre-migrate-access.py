# Copyright 2026 VentorTech OU
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    # Legacy-model bindings cannot be reused by the new ir.access data files.
    env = api.Environment(cr, SUPERUSER_ID, {})
    env['ir.model.data'].search([
        ('module', '=', 'product_multiple_barcodes'),
        ('model', '=', 'ir.model.access'),
    ]).unlink()
