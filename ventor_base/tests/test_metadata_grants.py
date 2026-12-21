# Copyright 2026 VentorTech OU
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

import importlib.util

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user
from odoo.tools.misc import file_path

from odoo.addons.ventor_base import _replace_app_metadata_grants
from odoo.addons.ventor_base.models.ir_access import APP_GRANT_NAMES


class TestVentorMetadataGrants(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Access = cls.env['ir.access']
        cls.group_user = cls.env.ref('base.group_user')
        cls.group_regular = cls.env.ref('base.group_user_regular')
        cls.fields_model = cls.env.ref('base.model_ir_model_fields')
        cls.data_model = cls.env.ref('base.model_ir_model_data')
        cls.fields_grant = cls.env.ref('ventor_base.access_ventor_model_fields')
        cls.data_grant = cls.env.ref('ventor_base.access_ventor_model_data')
        cls.light_user = new_test_user(cls.env, login='ventor_metadata_light', groups='base.group_user')
        cls.inventory_user = new_test_user(cls.env, login='ventor_metadata_inventory', groups='stock.group_stock_user')

    def _app_grant_vals(self, model, group, **vals):
        name = 'ir.model.fields user' if model == self.fields_model else 'ir.model.data user'
        return dict({'name': name, 'model_id': model.id, 'group_id': group.id, 'operation': 'r'}, **vals)

    def _existing_app_grant(self, model, group, operation='r'):
        """A row like the ones the Ventor app created before the module was installed."""
        grant = self.Access.create(self._app_grant_vals(model, self.group_regular, operation=operation))
        grant.group_id = group
        return grant

    def _app_grants(self, model):
        return self.Access.with_context(active_test=False).search([
            ('model_id', '=', model.id),
            ('name', 'in', APP_GRANT_NAMES),
        ]).filtered(lambda grant: not grant.get_external_id()[grant.id])

    def _group_user_reads(self, model):
        return self.Access.search([
            ('model_id', '=', model.id),
            ('group_id', '=', self.group_user.id),
            ('for_read', '=', True),
        ])

    def test_provide_access_gives_read_to_regular_users_only(self):
        self.assertEqual(self.light_user.role, 'light_user')
        self.env['res.config.settings'].create({}).add_ventor_access()

        grants = self.fields_grant | self.data_grant
        self.assertEqual(grants.group_id, self.group_regular)
        self.assertTrue(all(grants.mapped('active')))
        self.env.invalidate_all()
        for model_name in ('ir.model.fields', 'ir.model.data'):
            with self.subTest(model=model_name):
                with self.assertRaises(AccessError):
                    self.env[model_name].with_user(self.light_user).search_read([], ['id'], limit=1)
                self.assertTrue(self.env[model_name].with_user(self.inventory_user).search_read([], ['id'], limit=1))
        self.assertEqual(self.env['res.config.settings'].create({}).ventor_access_status, 'Access is provided')

    def _check_helper_replaces_app_grant(self, app_group):
        app_grant = self._existing_app_grant(self.fields_model, app_group)
        self.assertFalse(self.fields_grant.active)

        _replace_app_metadata_grants(self.env)

        self.assertTrue(self.fields_grant.active)
        self.assertEqual(self.fields_grant.group_id, self.group_regular)
        self.assertFalse(app_grant.active)
        # No app row gives read on ir.model.data, so Ventor's row stays as it was.
        self.assertFalse(self.data_grant.active)

    def test_helper_replaces_released_app_grants(self):
        self._check_helper_replaces_app_grant(self.group_user)

    def test_helper_replaces_app_grants_of_regular_users(self):
        # The app from LIGHT-015 on creates its rows for base.group_user_regular.
        self._check_helper_replaces_app_grant(self.group_regular)

    def test_app_grant_created_for_internal_users_goes_to_regular_users(self):
        read_by_operation = self._app_grant_vals(self.fields_model, self.group_user)
        read_by_flag = self._app_grant_vals(self.data_model, self.group_user)
        del read_by_flag['operation']
        read_by_flag['for_read'] = True
        cases = (
            ('without from_ventor', self.Access, read_by_operation),
            ('with from_ventor', self.Access.with_context(from_ventor=True), read_by_operation),
            ('read given by for_read', self.Access, read_by_flag),
        )
        for case, access_model, grant_vals in cases:
            with self.subTest(case=case):
                grant = access_model.create(grant_vals)
                self.assertEqual(grant.group_id, self.group_regular)
                self.assertTrue(grant.for_read)
                self.assertFalse(self._group_user_reads(grant.model_id))

    def test_repeated_app_grants_do_not_pile_up(self):
        self.env['res.config.settings'].create({}).add_ventor_access()
        for _index in range(3):
            self.Access.create(self._app_grant_vals(self.fields_model, self.group_user))

        app_grants = self._app_grants(self.fields_model)
        self.assertLessEqual(len(app_grants.filtered('active')), 1)
        self.assertLessEqual(len(app_grants.filtered(lambda grant: not grant.active)), 1)
        self.assertFalse(self._group_user_reads(self.fields_model))

    def test_repeated_app_grants_without_ventor_grant_do_not_pile_up(self):
        for _index in range(3):
            self.Access.create(self._app_grant_vals(self.fields_model, self.group_user))

        app_grants = self._app_grants(self.fields_model)
        self.assertEqual(len(app_grants.filtered('active')), 1)
        self.assertEqual(app_grants.filtered('active').group_id, self.group_regular)
        self.assertLessEqual(len(app_grants.filtered(lambda grant: not grant.active)), 1)

    def test_app_grant_turning_read_on_goes_to_regular_users(self):
        grant = self._existing_app_grant(self.fields_model, self.group_user, operation='c')
        self.assertEqual(grant.group_id, self.group_user)

        grant.write({'for_read': True})

        self.assertEqual(grant.group_id, self.group_regular)
        self.assertTrue(grant.for_read)

    def test_foreign_grant_goes_to_regular_users_only_with_from_ventor(self):
        with_ventor, without_ventor = self.Access.create([
            {
                'name': 'Custom metadata access',
                'model_id': self.fields_model.id,
                'group_id': self.group_user.id,
                'operation': 'c',
            }
            for _index in range(2)
        ])

        with_ventor.with_context(from_ventor=True).write({'for_read': True})
        without_ventor.write({'for_read': True})

        self.assertEqual(with_ventor.group_id, self.group_regular)
        self.assertEqual(without_ventor.group_id, self.group_user)

    def test_foreign_grant_created_without_from_ventor_keeps_its_group(self):
        partner_model = self.env.ref('base.model_res_partner')
        grants = self.Access.create([
            {
                'name': 'Custom metadata access',
                'model_id': self.fields_model.id,
                'group_id': self.group_user.id,
                'operation': 'r',
            },
            # The app's name on another model is not an app row.
            {
                'name': 'ir.model.fields user',
                'model_id': partner_model.id,
                'group_id': self.group_user.id,
                'operation': 'r',
            },
        ])
        self.assertEqual(grants.group_id, self.group_user)

    def test_upgrade_from_19_moves_the_grant_to_regular_users(self):
        # Left by the 19.x grant: the old Provide Access button or the released apps.
        legacy_grant = self._existing_app_grant(self.data_model, self.group_user)
        spec = importlib.util.spec_from_file_location(
            'ventor_base_post_migrate_access',
            file_path('ventor_base/migrations/20.0.2.7.0/post-migrate-access.py'),
        )
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)

        migration.migrate(self.env.cr, '19.0.2.7.0')
        self.env.invalidate_all()

        self.assertTrue(self.data_grant.active)
        self.assertEqual(self.data_grant.group_id, self.group_regular)
        self.assertFalse(legacy_grant.active)
        self.assertFalse(self.fields_grant.active)
        self.assertFalse(self._group_user_reads(self.data_model))
