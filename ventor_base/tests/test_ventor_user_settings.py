# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

import json
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests.common import TransactionCase, new_test_user


class TestVentorUserSettings(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.warehouse = cls.env['stock.warehouse'].search([
            ('company_id', '=', cls.company.id),
        ], limit=1)
        cls.worker = new_test_user(
            cls.env,
            login='ventor_settings_worker',
            groups='stock.group_stock_user',
            company_id=cls.company.id,
            company_ids=[Command.set(cls.company.ids)],
            allowed_warehouse_ids=[Command.set(cls.warehouse.ids)],
            allowed_operation_type_ids=[Command.set(cls.warehouse.in_type_id.ids)],
        )
        cls.portal = new_test_user(
            cls.env, login='ventor_settings_portal', groups='base.group_portal',
        )

    def test_read_and_save_settings_as_stock_user(self):
        self.env['ir.config_parameter'].set_str('ventor_base.custom_package_name', 'com.ventor.test')
        self.env.invalidate_all()
        profile = self.worker.with_user(self.worker)
        self.assertEqual(profile.custom_package_name, 'com.ventor.test')
        self.assertTrue(profile.ventor_base_version.startswith('20.0.'))
        settings = json.loads(profile.ventor_global_settings)
        self.assertEqual(
            [operation['id'] for operation in settings['operation_types']],
            self.warehouse.in_type_id.ids,
        )
        self.assertNotIn('wave_picking', settings)
        self.assertNotIn('check_shipping_information', settings['operation_types'][0]['settings'])
        self.assertIn('hide_qty_to_receive', settings['operation_types'][0]['settings'])

        profile.write({
            'ventor_user_settings': '{"menu": true}',
            'ventor_filter_settings': '{"filter": 42}',
        })
        self.assertEqual(profile.ventor_user_settings, '{"menu": true}')
        self.assertEqual(profile.ventor_filter_settings, '{"filter": 42}')

    def test_mobile_settings_cache_respects_requesting_user(self):
        admin_settings = json.loads(self.worker.ventor_global_settings)
        worker_settings = json.loads(self.worker.with_user(self.worker).ventor_global_settings)
        self.assertGreater(len(admin_settings['operation_types']), len(worker_settings['operation_types']))
        self.assertEqual(
            [operation['id'] for operation in worker_settings['operation_types']],
            self.warehouse.in_type_id.ids,
        )

    def test_batch_picking_is_enabled_on_install(self):
        self.assertTrue(self.worker.with_user(self.worker).has_group('stock.group_stock_picking_batch'))

    def test_portal_settings_keep_self_only_write(self):
        self.env.invalidate_all()
        profile = self.portal.with_user(self.portal)
        values = profile.read(['ventor_user_settings', 'ventor_global_settings'])[0]
        self.assertEqual(json.loads(values['ventor_global_settings'])['operation_types'], [])
        profile.write({'ventor_user_settings': '{"menu": false}'})
        self.assertEqual(profile.ventor_user_settings, '{"menu": false}')
        with self.assertRaises(AccessError):
            self.worker.with_user(self.portal).write({'ventor_user_settings': '{}'})

    def test_warehouse_permissions_are_not_self_writeable(self):
        self.env.invalidate_all()
        profile = self.worker.with_user(self.worker)
        with self.assertRaises(AccessError):
            profile.write({'ventor_filter_settings': '{}', 'allowed_warehouse_ids': [Command.clear()]})
        with self.assertRaises(AccessError):
            profile.write({'allowed_operation_type_ids': [Command.clear()]})
        with self.assertRaises(AccessError):
            self.portal.with_user(self.worker).write({'ventor_user_settings': '{}'})

    def test_batch_create_preserves_explicit_warehouse_assignments(self):
        values = {
            'group_ids': [Command.set(self.env.ref('stock.group_stock_user').ids)],
            'company_id': self.company.id,
            'company_ids': [Command.set(self.company.ids)],
        }
        first, second = self.env['res.users'].create([
            dict(
                values,
                name='Ventor Warehouse One',
                login='ventor_warehouse_one',
                allowed_warehouse_ids=[Command.set(self.warehouse.ids)],
            ),
            dict(
                values,
                name='Ventor Warehouse Two',
                login='ventor_warehouse_two',
            ),
        ])
        self.assertEqual(first.allowed_warehouse_ids, self.warehouse)
        self.assertFalse(second.allowed_warehouse_ids)
        self.assertFalse(second.allowed_operation_type_ids)

    def test_new_user_gets_operation_types_of_allowed_warehouses(self):
        warehouse_types = self.env['stock.picking.type'].search([('warehouse_id', '=', self.warehouse.id)])
        user = new_test_user(
            self.env,
            login='ventor_new_user_warehouse',
            groups='base.group_user',
            allowed_warehouse_ids=[Command.set(self.warehouse.ids)],
        )
        self.assertEqual(user.allowed_operation_type_ids, warehouse_types)
        # Operation types given explicitly on creation are kept.
        self.assertEqual(self.worker.allowed_operation_type_ids, self.warehouse.in_type_id)


class TestVentorMetadataAccess(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.employee = new_test_user(
            cls.env,
            login='ventor_metadata_employee',
            groups='stock.group_stock_manager',
        )

    def test_provide_access_activates_read_only_grants(self):
        settings = self.env['res.config.settings'].create({})
        model_names = ('ir.model.fields', 'ir.model.data')
        self.assertEqual(settings.ventor_access_status, 'Access is not provided')
        self.env.invalidate_all()
        for name in model_names:
            self.assertFalse(self.env[name].with_user(self.employee).has_access('read'))

        settings.add_ventor_access()
        settings.add_ventor_access()
        self.assertEqual(settings.ventor_access_status, 'Access is provided')
        self.env.invalidate_all()
        for name in model_names:
            model = self.env[name].with_user(self.employee)
            self.assertTrue(model.has_access('read'))
            self.assertFalse(model.has_access('write'))

    def test_settings_access_required_to_grant_metadata(self):
        settings = self.env['res.config.settings'].create({})
        self.env.invalidate_all()
        with self.assertRaises(AccessError):
            settings.with_user(self.employee).add_ventor_access()
        self.assertEqual(settings.ventor_access_status, 'Access is not provided')

    def test_provide_access_rejects_modified_grants(self):
        settings = self.env['res.config.settings'].create({})
        grant = self.env.ref('ventor_base.access_ventor_model_data')
        other_grant = self.env.ref('ventor_base.access_ventor_model_fields')
        for field, value in {
            'operation': 'ru',
            'model_id': self.env.ref('base.model_res_partner').id,
            'group_id': self.env.ref('base.group_system').id,
            'domain': "[('id', '=', 1)]",
        }.items():
            with self.subTest(field=field):
                original = grant[field]
                grant[field] = value
                with self.assertRaises(UserError):
                    settings.add_ventor_access()
                self.assertFalse(grant.active or other_grant.active)
                grant[field] = original

    def test_outgoing_routing_requires_a_compatible_addon(self):
        config = self.env['res.config.settings']
        with patch('odoo.addons.ventor_base.models.res_config.get_manifest', return_value={'installable': False}):
            settings = config.new({'module_outgoing_routing': True})
            response = settings._onchange_module_outgoing_routing()
            self.assertEqual(response['warning']['title'], 'Warning')
            self.assertIn('compatible with this Odoo server', response['warning']['message'])
            self.assertFalse(settings.module_outgoing_routing)
            settings = config.create({'module_outgoing_routing': True})
            with self.assertRaises(UserError):
                settings.execute()

    def test_missing_outgoing_routing_keeps_the_original_warning(self):
        config = self.env['res.config.settings'].new({'module_outgoing_routing': True})
        with patch('odoo.addons.ventor_base.models.res_config.get_manifest', return_value={}):
            self.assertEqual(config._onchange_module_outgoing_routing()['warning'], {
                'title': 'Warning',
                'message': (
                    'The module cannot be installed. '
                    'To install the Outgoing Routing module, please add it to your server.\n\n'
                    'Our repository: https://github.com/ventor-tech/merp'
                ),
            })
