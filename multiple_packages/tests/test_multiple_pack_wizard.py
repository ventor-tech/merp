# Copyright 2026 VentorTech OU
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from odoo.tests.common import TransactionCase


class TestMultiplePackWizard(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.warehouse = cls.env['stock.warehouse'].search([('company_id', '=', cls.env.company.id)], limit=1)
        cls.product = cls.env['product.product'].create({'name': 'Packed product', 'is_storable': True})
        cls.env['stock.quant']._update_available_quantity(cls.product, cls.warehouse.lot_stock_id, 10)
        cls.package_type = cls.env['stock.package.type'].create({'name': 'Box without carrier'})
        cls.delivery_product = cls.env['product.product'].create({'name': 'Delivery', 'type': 'service'})

    def _create_delivery(self, delivery_type=False):
        carrier = delivery_type and self.env['delivery.carrier'].create({
            'name': delivery_type,
            'delivery_type': delivery_type,
            'product_id': self.delivery_product.id,
        })
        customers = self.env.ref('stock.stock_location_customers')
        picking = self.env['stock.picking'].create({
            'picking_type_id': self.warehouse.out_type_id.id,
            'location_id': self.warehouse.lot_stock_id.id,
            'location_dest_id': customers.id,
            'carrier_id': carrier and carrier.id,
            'move_ids': [(0, 0, {
                'product_id': self.product.id,
                'product_uom_qty': 4,
                'location_id': self.warehouse.lot_stock_id.id,
                'location_dest_id': customers.id,
            })],
        })
        picking.action_confirm()
        picking.action_assign()
        return picking

    def _create_wizard(self, move_line):
        action = move_line.action_open_multiple_pack_wizard()
        return self.env['multiple.pack.wizard'].with_context(action['context']).create({'number_of_packages': 2})

    def test_package_details_offers_package_types_of_carriers_without_integration(self):
        for delivery_type in ('fixed', 'base_on_rule'):
            with self.subTest(delivery_type=delivery_type):
                picking = self._create_delivery(delivery_type)
                action = self._create_wizard(picking.move_line_ids).action_pack()

                self.assertEqual(action['res_model'], 'multiple.pack.package.details.wizard')
                carrier_package_type = action['context']['carrier_package_type']
                self.assertEqual(carrier_package_type, 'none')
                package_types = self.env['stock.package.type'].search([
                    ('package_carrier_type', '=', carrier_package_type),
                ])
                self.assertIn(self.package_type, package_types)

