# Copyright 2026 VentorTech OU
# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).

import logging

from odoo import api, models

_logger = logging.getLogger(__name__)

# Rows that the Ventor app creates at an administrator's login, with no XML ID.
APP_GRANT_NAMES = ('ir.model.fields user', 'ir.model.data user')
METADATA_MODELS = ('ir.model.fields', 'ir.model.data')


def _gives_read(vals):
    return bool(vals.get('for_read')) or 'r' in (vals.get('operation') or '')


class IrAccess(models.Model):
    _inherit = 'ir.access'

    @api.model
    def _must_bind_ventor_grant_to_regular(self, model_id, group_id, vals, is_app_grant):
        """Whether a grant created or changed with ``vals`` must go to regular users.

        The released Ventor apps give read on ir.model.fields and ir.model.data to
        base.group_user, Light users included. They do it before they save the session,
        so the call usually carries no ``from_ventor``: app rows are recognized by their
        shape (``is_app_grant``, called only when the other conditions hold).
        """
        metadata_model_ids = {self.env['ir.model']._get_id(model) for model in METADATA_MODELS}
        return (
            model_id in metadata_model_ids
            and group_id == self.env.ref('base.group_user').id
            and _gives_read(vals)
            and (bool(self.env.context.get('from_ventor')) or is_app_grant())
        )

    def _is_ventor_app_grant(self):
        self.ensure_one()
        return (
            self.name in APP_GRANT_NAMES
            and self.model_id.model in METADATA_MODELS
            and not self.get_external_id()[self.id]
        )

    @api.model
    def _has_active_regular_metadata_read(self, model_id):
        return bool(self.search_count([
            ('model_id', '=', model_id),
            ('group_id', '=', self.env.ref('base.group_user_regular').id),
            ('for_read', '=', True),
            ('domain', 'in', [False, '[]']),
        ], limit=1))

    @api.model
    def _prune_ventor_app_grants(self, model_ids):
        """Keep at most one active and one inactive app row per metadata model."""
        try:
            with self.env.cr.savepoint():
                group_user = self.env.ref('base.group_user')
                group_regular = self.env.ref('base.group_user_regular')
                app_grants = self.with_context(active_test=False).search([
                    ('model_id', 'in', list(model_ids)),
                    ('group_id', 'in', (group_user | group_regular).ids),
                    ('name', 'in', APP_GRANT_NAMES),
                ], order='id desc').filtered(lambda grant: not grant.get_external_id()[grant.id])
                for model_id in model_ids:
                    model_grants = app_grants.filtered(lambda grant: grant.model_id.id == model_id)
                    active_regular = model_grants.filtered(
                        lambda grant: grant.active and grant.group_id == group_regular
                    )
                    active_regular[1:].active = False
                    model_grants.filtered(lambda grant: not grant.active)[1:].unlink()
        except Exception:  # noqa: BLE001 - the released apps log the administrator out on any error
            _logger.warning("Could not prune the Ventor app metadata grants", exc_info=True)

    @api.model_create_multi
    def create(self, vals_list):
        app_model_ids = set()
        bound_vals_list = []
        for vals in vals_list:
            if self._must_bind_ventor_grant_to_regular(
                vals.get('model_id'), vals.get('group_id'), vals,
                lambda vals=vals: vals.get('name') in APP_GRANT_NAMES,
            ):
                vals = dict(vals, group_id=self.env.ref('base.group_user_regular').id)
                if vals.get('name') in APP_GRANT_NAMES:
                    if self._has_active_regular_metadata_read(vals['model_id']):
                        vals['active'] = False
                    app_model_ids.add(vals['model_id'])
            bound_vals_list.append(vals)
        accesses = super().create(bound_vals_list)
        if app_model_ids:
            self._prune_ventor_app_grants(app_model_ids)
        return accesses

    def write(self, vals):
        if not _gives_read(vals):
            return super().write(vals)
        to_bind = self.filtered(lambda access: self._must_bind_ventor_grant_to_regular(
            vals.get('model_id', access.model_id.id),
            vals.get('group_id', access.group_id.id),
            vals,
            access._is_ventor_app_grant,
        ))
        if not to_bind:
            return super().write(vals)
        app_model_ids = {access.model_id.id for access in to_bind if access._is_ventor_app_grant()}
        result = super(IrAccess, to_bind).write(dict(vals, group_id=self.env.ref('base.group_user_regular').id))
        others = self - to_bind
        if others:
            result = super(IrAccess, others).write(vals) and result
        if app_model_ids:
            self._prune_ventor_app_grants(app_model_ids)
        return result
