from unittest.mock import patch

from odoo import Command
from odoo.exceptions import UserError, ValidationError
from odoo.tests import TransactionCase, new_test_user


class TestStockParity(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.warehouse = cls.env.ref('stock.warehouse0')
        cls.receipts = cls.warehouse.in_type_id
        cls.receipts.write({
            'prohibit_validation_incomplete_transfer': True,
            'create_backorder': 'never',
        })
        cls.unit = cls.env.ref('uom.product_uom_unit')
        cls.pack = cls.env.ref('uom.product_uom_pack_6')
        cls.product = cls.env['product.product'].create({
            'name': 'Ventor test product',
            'is_storable': True,
            'uom_id': cls.unit.id,
            'uom_ids': [Command.link(cls.pack.id)],
        })

    def _create_receipt(self, expected_quantity, lines):
        locations = {
            'location_id': self.receipts.default_location_src_id.id,
            'location_dest_id': self.receipts.default_location_dest_id.id,
        }
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.receipts.id,
            'move_ids': [Command.create({
                'product_id': self.product.id,
                'product_uom_qty': expected_quantity,
                **locations,
            })],
            **locations,
        })
        picking.action_confirm()
        self.env['stock.move.line'].create([
            {
                'move_id': picking.move_ids.id,
                'product_id': self.product.id,
                'uom_id': uom.id,
                'quantity': quantity,
                'picked': picked,
                **locations,
            }
            for uom, quantity, picked in lines
        ])
        return picking

    def _create_inventory_user(self, login, groups='stock.group_stock_user'):
        return new_test_user(
            self.env, login=login, groups=groups,
            context={'no_reset_password': True},
            allowed_warehouse_ids=[Command.link(self.warehouse.id)],
        )

    def _create_count(self, inventory_quantity):
        return self.env['stock.quant'].create({
            'product_id': self.product.id,
            'location_id': self.warehouse.lot_stock_id.id,
            'inventory_quantity': inventory_quantity,
        })

    def test_picks_can_be_completed_using_a_different_uom(self):
        picking = self._create_receipt(6, [(self.pack, 1, True)])

        picking.with_context(from_ventor=True).button_validate()

        self.assertEqual(picking.state, 'done')
        self.assertEqual(picking.move_ids.quantity, 6)

    def test_ventor_does_not_count_unpicked_lines_as_processed(self):
        picking = self._create_receipt(12, [(self.pack, 1, True), (self.unit, 6, False)])

        with self.assertRaisesRegex(UserError, 'contains unprocessed products'):
            picking.with_context(from_ventor=True).button_validate()

        self.assertNotEqual(picking.state, 'done')
        picking.button_validate()
        self.assertEqual(picking.state, 'done')

    def test_picking_report_renders_without_a_sales_order(self):
        picking = self._create_receipt(6, [(self.pack, 1, True)])
        picking.company_id.barcode_on_picking_document = True
        reports = self.env['ir.actions.report']

        with patch.object(type(reports), 'barcode', return_value=b'barcode'):
            html, _ = reports._render_qweb_html('stock.action_report_picking', picking.ids)

        self.assertIn(picking.name.encode(), html)

    def test_inventory_user_can_apply_as_in_19(self):
        worker = self._create_inventory_user('ventor_inventory_counter')
        quant = self._create_count(3)

        self.env.invalidate_all()
        quant.with_user(worker).action_apply_inventory()

        self.assertEqual(quant.quantity, 3)

    def test_inventory_validator_can_apply(self):
        validator = self._create_inventory_user(
            'ventor_inventory_validator',
            'stock.group_stock_user,ventor_base.merp_user_validate_inventory_adjustment',
        )
        quant = self._create_count(3)

        self.env.invalidate_all()
        quant.with_user(validator).action_apply_inventory()

        self.assertEqual(quant.quantity, 3)

    def test_inventory_manager_can_apply(self):
        manager = self._create_inventory_user('ventor_inventory_manager', 'stock.group_stock_manager')
        quant = self._create_count(3)

        self.env.invalidate_all()
        quant.with_user(manager).action_apply_inventory()

        self.assertEqual(quant.quantity, 3)

    def test_inventory_user_can_scrap_stock_from_an_allowed_warehouse(self):
        worker = self._create_inventory_user('ventor_scrap_worker')
        location = self.warehouse.lot_stock_id
        scrap_location = location.company_id.scrap_location_id
        self.env['stock.quant']._update_available_quantity(self.product, location, 3)

        self.env.invalidate_all()
        scrap = self.env['stock.move'].with_user(worker).create({
            'is_scrap': True,
            'product_id': self.product.id,
            'location_id': location.id,
            'location_dest_id': scrap_location.id,
            'quantity': 1,
        })
        scrap.action_scrap()

        self.assertEqual(scrap.state, 'done')
        self.assertEqual(self.env['stock.quant']._get_available_quantity(self.product, location), 2)

    def test_inventory_validation_can_require_a_lot(self):
        self.warehouse.company_id.force_lot_validation_on_inventory_adjustment = True
        tracked = self.env['product.product'].create({
            'name': 'Ventor lot-tracked product',
            'is_storable': True,
            'tracking': 'lot',
        })
        quant = self.env['stock.quant'].create({
            'product_id': tracked.id,
            'location_id': self.warehouse.lot_stock_id.id,
        })

        with self.assertRaisesRegex(ValidationError, 'Lot/Serial number'):
            quant.write({'inventory_quantity': 3})
