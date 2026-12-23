Please read our detailed guide about optimal picking routes in your warehouse here - https://ventor.tech/warehouse-management/how-to-build-picking-routes-in-your-warehouse-for-walking-minimization/

|

Read also Picking and Packing optimization guide - https://ventor.tech/mobile/pick-more-walk-less-full-picking-and-packing-optimization-in-odoo/

|

==========================
 Quick configuration guide
==========================

|

1. Install the Ventor Outgoing routing module on your Odoo server (and all dependencies)
2. Assign removal priority (sequence) for each location. You can do it manually or `import <https://ventor.tech/warehouse-management/how-to-build-picking-routes-in-your-warehouse-for-walking-minimization/#upload-route>`_ a .csv file

|

.. image:: images/image7.png
   :width: 800px

|

3. Go to Settings > Ventor/mERP. Set up needed Picking strategy and Reservation strategy

|

.. image:: images/image8.png
   :width: 800px

|

\*Reservation strategy available for Odoo 12 and higher

Change Log
##########

|

* 20.0.1.4.0
    - Ported to Odoo 20.0: Batch Picking is now part of Inventory, UoM and report fields updated.

* 19.0.1.4.0 (2025-10-27)
    - Fixed issue by Quantity Reservation Strategy
    - Fixed issue with “By Location Priority” removal strategy

* 19.0.1.3.0 (2025-03-07)
    - Optimizing data serialization
    - Fixed displaying Sale Order barcode on report

* 19.0.1.2.0 (2024-01-24)
    - Fixed issue printing picking operations failed for transfers included entire packages

* 19.0.1.1.0 (2024-11-04)
    - Fixed tests
