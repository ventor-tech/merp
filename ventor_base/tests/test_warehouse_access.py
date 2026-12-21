# Copyright 2026 VentorTech OU
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user


class TestWarehouseAccess(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.warehouse = cls.env['stock.warehouse'].search([
            ('company_id', '=', cls.company.id),
        ], limit=1)
        cls.other_warehouse = cls.env['stock.warehouse'].create({
            'name': 'Second Ventor Warehouse',
            'code': 'VB20',
            'company_id': cls.company.id,
        })
        other_company = cls.env['res.company'].create({'name': 'Second Ventor Company'})
        cls.foreign_warehouse = cls.env['stock.warehouse'].search([
            ('company_id', '=', other_company.id),
        ], limit=1)
        cls.warehouses = cls.warehouse | cls.other_warehouse | cls.foreign_warehouse
        user_values = {
            'context': {'no_reset_password': True},
            'company_id': cls.company.id,
            'company_ids': [Command.set((cls.company | other_company).ids)],
            'allowed_warehouse_ids': [Command.set(cls.warehouse.ids)],
            'allowed_operation_type_ids': [Command.set(cls.warehouse.out_type_id.ids)],
        }
        cls.worker = new_test_user(cls.env, login='ventor_worker', groups='stock.group_stock_user', **user_values)
        cls.manager = new_test_user(cls.env, login='ventor_manager', groups='stock.group_stock_manager', **user_values)
        cls.employee = new_test_user(cls.env, login='ventor_employee', groups='base.group_user', **user_values)

    def _as_user(self, records, user):
        self.env.invalidate_all()
        return records.with_user(user).with_context(allowed_company_ids=self.company.ids)

    def _visible(self, records, user):
        return self._as_user(records, user).search([('id', 'in', records.ids)])

    def test_warehouse_roles_and_active_company(self):
        self.assertEqual(self.employee.role, 'light_user')
        for user in self.worker | self.employee:
            self.assertEqual(self._visible(self.warehouses, user).ids, self.warehouse.ids)
            with self.assertRaises(AccessError):
                self._as_user(self.other_warehouse, user).read(['name'])
        self.assertCountEqual(
            self._visible(self.warehouses, self.manager).ids,
            (self.warehouse | self.other_warehouse).ids,
        )

    def test_light_user_respects_allowed_warehouses(self):
        """Light users only read the Community models that base.group_user can read."""
        self.assertEqual(self.employee.role, 'light_user')
        product = self.env['product.product'].create({'name': 'Ventor Light Item', 'is_storable': True})
        allowed_location = self.warehouse.lot_stock_id
        other_location = self.other_warehouse.lot_stock_id
        customer_location = self.env.ref('stock.stock_location_customers')

        moves = self.env['stock.move'].create([
            {
                'product_id': product.id,
                'product_uom_qty': 1,
                'location_id': location.id,
                'location_dest_id': customer_location.id,
            }
            for location in (allowed_location | other_location)
        ])
        move_lines = self.env['stock.move.line'].create([
            {
                'move_id': move.id,
                'product_id': product.id,
                'location_id': move.location_id.id,
                'location_dest_id': move.location_dest_id.id,
            }
            for move in moves
        ])
        packages = self.env['stock.package'].create([
            {'name': name} for name in ('Ventor light allowed', 'Ventor light restricted', 'Ventor light empty')
        ])
        quant_model = self.env['stock.quant']
        for location, package in zip((allowed_location | other_location), packages):
            quant_model._update_available_quantity(product, location, 1, package_id=package)

        records_by_model = {
            'stock.warehouse': self.warehouse | self.other_warehouse,
            'stock.location': allowed_location | other_location | customer_location,
            'stock.picking.type': self.warehouse.out_type_id | self.warehouse.in_type_id | self.other_warehouse.out_type_id,
            'stock.quant': quant_model.search([('product_id', '=', product.id)]),
            'stock.package': packages,
            'stock.move.line': move_lines,
        }
        # Visible records per model: (Light user and Inventory / User, Inventory / Administrator).
        expected_counts = {
            'stock.warehouse': (1, 2),
            'stock.location': (2, 3),
            'stock.picking.type': (1, 3),
            'stock.quant': (1, 2),
            'stock.package': (2, 3),
            'stock.move.line': (1, 2),
        }
        for model_name, records in records_by_model.items():
            restricted_count, manager_count = expected_counts[model_name]
            with self.subTest(model=model_name):
                self.assertEqual(len(self._visible(records, self.employee)), restricted_count)
                self.assertEqual(len(self._visible(records, self.worker)), restricted_count)
                self.assertEqual(len(self._visible(records, self.manager)), manager_count)

        # Restrictions follow Allowed Warehouses changes without a restart.
        self.employee.allowed_warehouse_ids = [Command.link(self.other_warehouse.id)]
        self.assertCountEqual(
            self._visible(self.warehouse | self.other_warehouse, self.employee).ids,
            (self.warehouse | self.other_warehouse).ids,
        )
        self.assertEqual(self.employee.role, 'light_user')

    def test_operation_type_restricts_transfers_and_batches(self):
        picking_types = self.warehouse.out_type_id | self.warehouse.in_type_id
        pickings = self.env['stock.picking'].create([
            {'picking_type_id': operation.id} for operation in picking_types
        ])
        batches = self.env['stock.picking.batch'].create([
            {'picking_type_id': operation.id} for operation in picking_types
        ] + [{}])
        for records in (picking_types, pickings):
            self.assertEqual(self._visible(records, self.worker).ids, records[0].ids)
            self.assertCountEqual(self._visible(records, self.manager).ids, records.ids)
        self.assertCountEqual(self._visible(batches, self.worker).ids, (batches[0] | batches[2]).ids)
        self.assertTrue(self._as_user(pickings[0], self.worker).write({'origin': 'Allowed transfer'}))
        with self.assertRaises(AccessError):
            self._as_user(pickings[1], self.worker).write({'origin': 'Restricted transfer'})

    def test_locations_and_stock_records_respect_allowed_warehouses(self):
        product = self.env['product.product'].create({'name': 'Ventor Access Item', 'is_storable': True})
        allowed_location = self.warehouse.lot_stock_id
        other_location = self.other_warehouse.lot_stock_id
        customer_location = self.env.ref('stock.stock_location_customers')
        locations = allowed_location | other_location | customer_location
        self.assertCountEqual(
            self._visible(locations, self.worker).ids,
            (allowed_location | customer_location).ids,
        )

        move_values = {
            'product_id': product.id,
            'product_uom_qty': 1,
            'location_id': allowed_location.id,
        }
        allowed_move, cross_warehouse_move = self.env['stock.move'].create([
            dict(move_values, location_dest_id=location.id)
            for location in (customer_location | other_location)
        ])
        self.assertEqual(self._visible(allowed_move | cross_warehouse_move, self.worker).ids, allowed_move.ids)

        move_lines = self.env['stock.move.line'].create([
            {
                'move_id': move.id,
                'product_id': product.id,
                'location_id': move.location_id.id,
                'location_dest_id': move.location_dest_id.id,
            }
            for move in (allowed_move | cross_warehouse_move)
        ])
        self.assertEqual(self._visible(move_lines, self.worker).ids, move_lines[0].ids)

        quant_model = self.env['stock.quant']
        packages = self.env['stock.package'].create([
            {'name': name} for name in ('Ventor allowed package', 'Ventor restricted package', 'Ventor empty package')
        ])
        for location, package in zip((allowed_location | other_location), packages):
            quant_model._update_available_quantity(product, location, 1, package_id=package)
        quants = quant_model.search([('product_id', '=', product.id)])
        self.assertEqual(self._visible(quants, self.worker).location_id.ids, allowed_location.ids)
        self.assertCountEqual(self._visible(packages, self.worker).ids, (packages[0] | packages[2]).ids)
