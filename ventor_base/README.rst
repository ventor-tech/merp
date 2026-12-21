Ventor Base
=========================

Base module that allows relation between Ventor modules

Changelog
---------

20.0.2.7.0
**********
* Ported to Odoo 20.0, including stock access controls, Batch Picking and user settings.
* Preserved the warehouse and operation-type restrictions across upgrades.
* Fixed picking reports on installations without Sales.
* Odoo 20 Light users: installing Ventor Base no longer gives the Ventor Administrator role to Light users, so they stay Light. Any Ventor group, whether a Ventor role, menu or option on the user form, turns a Light user into a regular, paid user, so give Ventor roles to regular users only.
* If a user who should be Light became regular because of an earlier version of Ventor Base, open the user in Settings > Users, set Role to Light and save. Odoo then keeps only the light groups and removes the Ventor groups. Changing the role through the API does not remove them.
* Upgrade from Odoo 19: users who had the Ventor Administrator role on Odoo 19 keep it, and on Odoo 20 they are regular users. For each of them who should be Light, set Role to Light in the user form.

19.0.2.7.0 (2026-04-08)
***********************
* Optimized Allowed Warehouses assignment on warehouse creation

19.0.2.6.0 (2026-03-19)
***********************
* Added the setting "Prohibit Validation for incomplete transfers" to Operation Types

19.0.2.5.0 (2026-02-24)
***********************
* Added the setting "Show next product" to the Batch Picking, Wave Picking menus
* Added the setting "Confirm source package" to the Package Management menu
* Added the setting "Group lines" to the Wave Picking menu
* Added the setting "Use settings from Operation types" to Batch Picking, Cluster Picking, Wave Picking menus
* Added ability to hide product price for Ventor
* Added ability to hide operation types for users

19.0.2.4.0 (2025-11-20)
***********************
* Added functionality for displaying urgent transfers in the Warehouse Operations menu
* Added the setting "Fast count" to the Inventory Adjustments menu
* Added the setting "Default batch menu" to the Warehouse Operations menu
* Added the "Ventor Entire Package" setting for Operation Types

19.0.2.3.0 (2025-10-27)
***********************
* Added the setting "Scan source location once" to the Warehouse Operations, Batch Picking, Cluster Picking, Wave Picking menus
* Added the setting "Blind recheck" to the Order Recheck menu
* Added the setting "Group lines" to the Package Management menu
* Added the setting "Change Lots and S/N" to the Warehouse Operations menu
* Added the setting "Group lines" to the Batch Picking menu
