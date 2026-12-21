# Copyright 2026 VentorTech OU
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

from odoo.tests import TransactionCase, new_test_user, tagged

from odoo.addons.ventor_base import _post_init_hook


@tagged('post_install', '-at_install')
class TestInstallHookLightUsers(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.ventor_admin_role = cls.env.ref('ventor_base.ventor_role_admin')
        # Barcode / User is Enterprise, so the Light user holds only base.group_user.
        cls.light_user = new_test_user(cls.env, login='ventor_hook_light', groups='base.group_user')
        cls.inventory_user = new_test_user(cls.env, login='ventor_hook_inventory', groups='stock.group_stock_user')
        cls.administrator = new_test_user(cls.env, login='ventor_hook_admin', groups='base.group_system')
        cls.portal_user = new_test_user(cls.env, login='ventor_hook_portal', groups='base.group_portal')

    def _ventor_groups(self, user):
        ventor_group_ids = self.env['ir.model.data'].search([
            ('module', '=', 'ventor_base'),
            ('model', '=', 'res.groups'),
        ]).mapped('res_id')
        return user.all_group_ids.filtered(lambda group: group.id in ventor_group_ids)

    def test_install_hook_skips_light_and_portal_users(self):
        self.assertEqual(self.light_user.role, 'light_user')

        _post_init_hook(self.env)
        self.env.invalidate_all()

        users = self.light_user | self.inventory_user | self.administrator | self.portal_user
        self.assertEqual(
            users.filtered(lambda user: self.ventor_admin_role in user.all_group_ids),
            self.inventory_user | self.administrator,
        )
        self.assertEqual(self.light_user.role, 'light_user')
        self.assertFalse(self._ventor_groups(self.light_user))
        self.assertFalse(self._ventor_groups(self.portal_user))
