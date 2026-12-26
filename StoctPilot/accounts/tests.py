from django.test import TestCase
from django.urls import reverse

from businesses.models import Business
from accounts.models import User
from inventory.models import Warehouse, WarehouseAssignment


class TeamManagementAccessTests(TestCase):

    def setUp(self):
        self.business_a = Business.objects.create(name="Business A")
        self.business_b = Business.objects.create(name="Business B")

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

        self.foreign_admin = User.objects.create_user(
            username="admin_b",
            password="TestPass!2026Secure",
            business=self.business_b,
            role=User.Role.ADMIN,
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

        self.foreign_staff = User.objects.create_user(
            username="foreign_staff",
            password="TestPass!2026Secure",
            business=self.business_b,
            role=User.Role.STAFF,
        )

        self.warehouse_a = Warehouse.objects.create(
            business=self.business_a,
            name="Warehouse A",
        )

        self.warehouse_b = Warehouse.objects.create(
            business=self.business_a,
            name="Warehouse B",
        )

        WarehouseAssignment.objects.create(
            user=self.manager_a,
            warehouse=self.warehouse_a,
            assigned_by=self.admin,
        )

        WarehouseAssignment.objects.create(
            user=self.manager_b,
            warehouse=self.warehouse_b,
            assigned_by=self.admin,
        )

        WarehouseAssignment.objects.create(
            user=self.staff_a,
            warehouse=self.warehouse_a,
            assigned_by=self.manager_a,
        )

        WarehouseAssignment.objects.create(
            user=self.staff_b,
            warehouse=self.warehouse_b,
            assigned_by=self.manager_b,
        )

    def test_admin_can_view_business_team(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse("accounts:team_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "manager_a")
        self.assertContains(response, "staff_a")
        self.assertContains(response, "staff_b")
        self.assertNotContains(response, "foreign_staff")

    def test_manager_only_sees_own_staff(self):
        self.client.force_login(self.manager_a)

        response = self.client.get(reverse("accounts:team_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "staff_a")
        self.assertNotContains(response, "staff_b")
        self.assertNotContains(response, "foreign_staff")

    def test_staff_cannot_access_team_management(self):
        self.client.force_login(self.staff_a)

        response = self.client.get(reverse("accounts:team_list"))

        self.assertEqual(response.status_code, 403)

    def test_manager_cannot_edit_another_managers_staff(self):
        self.client.force_login(self.manager_a)

        response = self.client.get(
            reverse(
                "accounts:team_user_edit",
                args=[self.staff_b.pk],
            )
        )

        self.assertEqual(response.status_code, 403)

    def test_cross_business_user_cannot_be_edited(self):
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse(
                "accounts:team_user_edit",
                args=[self.foreign_staff.pk],
            )
        )

        self.assertEqual(response.status_code, 404)

    def test_manager_cannot_toggle_another_managers_staff(self):
        self.client.force_login(self.manager_a)

        response = self.client.post(
            reverse(
                "accounts:team_user_toggle_status",
                args=[self.staff_b.pk],
            )
        )

        self.assertEqual(response.status_code, 403)

        self.staff_b.refresh_from_db()
        self.assertTrue(self.staff_b.is_active)

    def test_admin_can_create_manager(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("accounts:team_user_create"),
            {
                "username": "new_manager",
                "first_name": "New",
                "last_name": "Manager",
                "email": "newmanager@example.com",
                "phone": "9876543210",
                "role": User.Role.MANAGER,
                "manager": "",
                "password1": "StrongPass!2026XYZ",
                "password2": "StrongPass!2026XYZ",
                "warehouses": [self.warehouse_a.pk],
            },
        )

        self.assertRedirects(
            response,
            reverse("accounts:team_list"),
        )

        new_user = User.objects.get(username="new_manager")
        self.assertEqual(new_user.role, User.Role.MANAGER)
        self.assertEqual(new_user.business, self.business_a)
        self.assertTrue(
            WarehouseAssignment.objects.filter(
                user=new_user,
                warehouse=self.warehouse_a,
            ).exists()
        )

    def test_manager_can_create_own_staff(self):
        self.client.force_login(self.manager_a)

        response = self.client.post(
            reverse("accounts:team_user_create"),
            {
                "username": "new_staff",
                "first_name": "New",
                "last_name": "Staff",
                "email": "newstaff@example.com",
                "phone": "9876543211",
                "role": User.Role.STAFF,
                "manager": self.manager_a.pk,
                "password1": "StrongPass!2026XYZ",
                "password2": "StrongPass!2026XYZ",
                "warehouses": [self.warehouse_a.pk],
            },
        )


        self.assertRedirects(
            response,
            reverse("accounts:team_list"),
        )

        new_user = User.objects.get(username="new_staff")
        self.assertEqual(new_user.role, User.Role.STAFF)
        self.assertEqual(new_user.manager, self.manager_a)
        self.assertTrue(
            WarehouseAssignment.objects.filter(
                user=new_user,
                warehouse=self.warehouse_a,
            ).exists()
        )

    def test_manager_cannot_promote_created_staff_to_manager(self):
        self.client.force_login(self.manager_a)

        response = self.client.post(
            reverse("accounts:team_user_create"),
            {
                "username": "tampered_staff",
                "first_name": "Tampered",
                "last_name": "Account",
                "email": "tampered@example.com",
                "phone": "9876543212",
                "role": User.Role.MANAGER,
                "manager": self.manager_b.pk,
                "password1": "StrongPass!2026XYZ",
                "password2": "StrongPass!2026XYZ",
                "warehouses": [self.warehouse_a.pk],
            },
        )


        self.assertRedirects(
            response,
            reverse("accounts:team_list"),
        )

        new_user = User.objects.get(username="tampered_staff")
        self.assertEqual(new_user.role, User.Role.STAFF)
        self.assertEqual(new_user.manager, self.manager_a)

    def test_manager_cannot_assign_staff_to_another_managers_warehouse(self):
        self.client.force_login(self.manager_a)

        response = self.client.post(
            reverse("accounts:team_user_create"),
            {
                "username": "invalid_warehouse_staff",
                "first_name": "Invalid",
                "last_name": "Warehouse",
                "email": "invalidwarehouse@example.com",
                "phone": "9876543213",
                "role": User.Role.STAFF,
                "manager": self.manager_a.pk,
                "password1": "StrongPass!2026XYZ",
                "password2": "StrongPass!2026XYZ",
                "warehouses": [self.warehouse_b.pk],
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            User.objects.filter(
                username="invalid_warehouse_staff"
            ).exists()
        )
