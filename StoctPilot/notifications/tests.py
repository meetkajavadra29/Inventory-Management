from django.test import TestCase
from django.urls import reverse

from accounts.models import User
from businesses.models import Business
from .models import AuditLog


class AuditLogAccessTests(TestCase):

    def setUp(self):
        self.business_a = Business.objects.create(
            name="Business A"
        )
        self.business_b = Business.objects.create(
            name="Business B"
        )

        self.admin = User.objects.create_user(
            username="admin_a",
            password="TestPass!2026Secure",
            business=self.business_a,
            role=User.Role.ADMIN,
        )

        self.manager_a = User.objects.create_user(
            username="manager_a",
            password="TestPass!2026Secure",
            business=self.business_a,
            role=User.Role.MANAGER,
        )

        self.manager_b = User.objects.create_user(
            username="manager_b",
            password="TestPass!2026Secure",
            business=self.business_a,
            role=User.Role.MANAGER,
        )

        self.staff_a = User.objects.create_user(
            username="staff_a",
            password="TestPass!2026Secure",
            business=self.business_a,
            manager=self.manager_a,
            role=User.Role.STAFF,
        )

        self.staff_b = User.objects.create_user(
            username="staff_b",
            password="TestPass!2026Secure",
            business=self.business_a,
            manager=self.manager_b,
            role=User.Role.STAFF,
        )

        self.foreign_admin = User.objects.create_user(
            username="foreign_admin",
            password="TestPass!2026Secure",
            business=self.business_b,
            role=User.Role.ADMIN,
        )

        self.admin_log = self.create_log(
            self.admin,
            "PRODUCT_CREATED",
            "Product",
            "Admin Product",
        )

        self.manager_log = self.create_log(
            self.manager_a,
            "STOCK_ADJUSTED",
            "StockMovement",
            "Manager Adjustment",
        )

        self.staff_log = self.create_log(
            self.staff_a,
            "SALE_CREATED",
            "Sale",
            "Staff Sale",
        )

        self.other_manager_log = self.create_log(
            self.manager_b,
            "PURCHASE_CREATED",
            "Purchase",
            "Other Manager Purchase",
        )

        self.other_staff_log = self.create_log(
            self.staff_b,
            "CUSTOMER_CREATED",
            "Customer",
            "Other Staff Customer",
        )

        self.foreign_log = self.create_log(
            self.foreign_admin,
            "PRODUCT_CREATED",
            "Product",
            "Foreign Product",
        )

    def create_log(self, user, action, table_name, object_repr):
        return AuditLog.objects.create(
            business=user.business,
            user=user,
            action=action,
            table_name=table_name,
            description=f"{action} test activity",
            object_repr=object_repr,
            old_values={"name": "Old value"},
            new_values={"name": "New value"},
        )

    def test_admin_can_view_all_business_logs(self):
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse("audit_log_list")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Admin Product")
        self.assertContains(response, "Manager Adjustment")
        self.assertContains(response, "Staff Sale")
        self.assertContains(response, "Other Manager Purchase")
        self.assertContains(response, "Other Staff Customer")
        self.assertNotContains(response, "Foreign Product")

    def test_manager_only_sees_own_and_own_staff_logs(self):
        self.client.force_login(self.manager_a)

        response = self.client.get(
            reverse("audit_log_list")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Manager Adjustment")
        self.assertContains(response, "Staff Sale")
        self.assertNotContains(response, "Other Manager Purchase")
        self.assertNotContains(response, "Other Staff Customer")
        self.assertNotContains(response, "Foreign Product")

    def test_staff_cannot_view_audit_logs(self):
        self.client.force_login(self.staff_a)

        response = self.client.get(
            reverse("audit_log_list")
        )

        self.assertEqual(response.status_code, 403)

    def test_admin_cannot_view_foreign_business_log_detail(self):
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse(
                "audit_log_detail",
                args=[self.foreign_log.pk],
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_manager_cannot_view_another_managers_log_detail(self):
        self.client.force_login(self.manager_a)

        response = self.client.get(
            reverse(
                "audit_log_detail",
                args=[self.other_manager_log.pk],
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_manager_can_view_own_staff_log_detail(self):
        self.client.force_login(self.manager_a)

        response = self.client.get(
            reverse(
                "audit_log_detail",
                args=[self.staff_log.pk],
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Old value")
        self.assertContains(response, "New value")

    def test_staff_cannot_view_audit_log_detail(self):
        self.client.force_login(self.staff_a)

        response = self.client.get(
            reverse(
                "audit_log_detail",
                args=[self.staff_log.pk],
            )
        )

        self.assertEqual(response.status_code, 403)

    def test_audit_search_filters_results(self):
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse("audit_log_list"),
            {"search": "Manager Adjustment"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Manager Adjustment")
        self.assertNotContains(response, "Staff Sale")

    def test_audit_action_filter(self):
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse("audit_log_list"),
            {"action": "SALE_CREATED"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Staff Sale")
        self.assertNotContains(response, "Manager Adjustment")
