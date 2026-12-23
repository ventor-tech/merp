# Copyright 2026 VentorTech OU
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install')
class TestWarehouseAccessLightBarcodeUser(TransactionCase):
    """Transfers, batches and moves need Barcode / User, which is Enterprise."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.barcode_group = cls.env.ref('stock_barcode.group_barcode_user', raise_if_not_found=False)
        if not cls.barcode_group:
            return
        cls.company = cls.env.company
        cls.warehouse = cls.env['stock.warehouse'].search([
            ('company_id', '=', cls.company.id),
        ], limit=1)
        cls.other_warehouse = cls.env['stock.warehouse'].create({
            'name': 'Second Ventor Barcode Warehouse',
            'code': 'VB21',
            'company_id': cls.company.id,
        })
        cls.light_user = new_test_user(
            cls.env,
            login='ventor_light_barcode',
            groups='stock_barcode.group_barcode_user',
            context={'no_reset_password': True},
            company_id=cls.company.id,
            company_ids=[Command.set(cls.company.ids)],
            allowed_warehouse_ids=[Command.set(cls.warehouse.ids)],
            allowed_operation_type_ids=[Command.set(cls.warehouse.in_type_id.ids)],
        )

    def setUp(self):
        super().setUp()
        if not self.barcode_group:
            self.skipTest('stock_barcode is not installed')

    def _as_user(self, records):
        self.env.invalidate_all()
        return records.with_user(self.light_user).with_context(allowed_company_ids=self.company.ids)

    def test_light_barcode_user_transfers_batches_and_moves(self):
        self.assertEqual(self.light_user.role, 'light_user')
        product = self.env['product.product'].create({'name': 'Ventor Barcode Item', 'is_storable': True})
        receipts = self.env['stock.picking'].create([
            {
                'picking_type_id': warehouse.in_type_id.id,
                'move_ids': [Command.create({
                    'product_id': product.id,
                    'product_uom_qty': 2,
                    'location_id': warehouse.in_type_id.default_location_src_id.id,
                    'location_dest_id': warehouse.lot_stock_id.id,
                })],
            }
            for warehouse in (self.warehouse | self.other_warehouse)
        ])
        receipts.action_confirm()
        batches = self.env['stock.picking.batch'].create([
            {'picking_type_id': receipt.picking_type_id.id} for receipt in receipts
        ] + [{}])

        self.assertEqual(self._as_user(receipts).search([('id', 'in', receipts.ids)]), receipts[0])
        self.assertCountEqual(
            self._as_user(batches).search([('id', 'in', batches.ids)]).ids,
            (batches[0] | batches[2]).ids,
        )
        self.assertEqual(self._as_user(receipts.move_ids).search([('id', 'in', receipts.move_ids.ids)]), receipts[0].move_ids)
        with self.assertRaises(AccessError):
            self._as_user(receipts[1]).read(['name'])

        allowed_receipt = self._as_user(receipts[0])
        allowed_receipt.move_ids.quantity = 2
        allowed_receipt.move_ids.picked = True
        allowed_receipt.button_validate()
        self.assertEqual(receipts[0].state, 'done')
        self.assertEqual(self.light_user.role, 'light_user')
