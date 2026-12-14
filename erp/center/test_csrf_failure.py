from django.contrib.auth.models import User
from django.test import Client, TestCase


class CsrfFailureTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        User.objects.create_user("phuhuynh", password="mat-khau-thu")

    def test_stale_login_form_returns_to_login_with_a_notice(self):
        response = self.client.post("/dang-nhap/", {"username": "phuhuynh", "password": "mat-khau-thu"})
        self.assertRedirects(response, "/dang-nhap/", fetch_redirect_response=False)
        page = self.client.get("/dang-nhap/")
        self.assertContains(page, "Trang đăng nhập đã mở quá lâu hoặc được gửi hai lần")

    def test_second_submit_after_login_goes_to_next(self):
        self.client.force_login(User.objects.get(username="phuhuynh"))
        response = self.client.post("/dang-nhap/", {"next": "/students/"})
        self.assertRedirects(response, "/students/", fetch_redirect_response=False)
        response = self.client.post("/dang-nhap/", {"next": "https://example.com/"})
        self.assertRedirects(response, "/", fetch_redirect_response=False)

    def test_stale_logout_returns_to_the_page_it_came_from(self):
        self.client.force_login(User.objects.get(username="phuhuynh"))
        response = self.client.post("/dang-xuat/", HTTP_REFERER="http://testserver/students/")
        self.assertRedirects(response, "http://testserver/students/", fetch_redirect_response=False)
        response = self.client.post("/dang-xuat/", HTTP_REFERER="https://example.com/x")
        self.assertRedirects(response, "/", fetch_redirect_response=False)
