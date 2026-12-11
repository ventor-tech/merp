# Copyright 2026 VentorTech OU
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from odoo import SUPERUSER_ID, Command, api
from odoo.tools import parse_version


def migrate(cr, version):
    if not version.startswith('19.') or parse_version(version) >= parse_version('19.0.2.5.0'):
        return

    env = api.Environment(cr, SUPERUSER_ID, {'active_test': False})
    for xmlid in (
        'ventor_base.show_next_product_wave_picking',
        'ventor_base.show_next_product_batch_picking',
    ):
        setting = env.ref(xmlid, raise_if_not_found=False)
        if setting:
            setting.description = (
                "Product field will show the next product to be picked. Use the setting during "
                "picking and delivery. It is recommended to disable the setting for the reception area"
            )

    users = env['res.users'].search([('share', '=', False), ('allowed_warehouse_ids', '!=', False)])
    operation_types = env['stock.picking.type'].search([
        ('warehouse_id', 'in', users.allowed_warehouse_ids.ids),
    ])
    types_by_warehouse = operation_types.grouped('warehouse_id')
    for warehouses, warehouse_users in users.grouped('allowed_warehouse_ids').items():
        operation_type_ids = [
            operation_type.id
            for warehouse in warehouses
            for operation_type in types_by_warehouse.get(warehouse, ())
        ]
        warehouse_users.allowed_operation_type_ids = [Command.set(operation_type_ids)]
