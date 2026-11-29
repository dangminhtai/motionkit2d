# Publishing và provenance

1.0.0 được upload bằng API token từ máy phát triển. Bản đó không có PyPI publish
attestation; không gọi SHA-256, test log hay file manifest tự viết là provenance.

PyPI tiếp nhận attestation cùng lúc upload file. Luồng cho các bản tiếp:

1. Source nằm trong repository public đã xác minh.
2. Build và kiểm wheel/source distribution trên GitHub Actions.
3. Cấu hình Trusted Publisher trong trang quản lý PyPI: GitHub owner, repository,
   workflow filename `publish.yml`, environment `pypi` phải khớp workflow.
4. Publish bằng `pypa/gh-action-pypi-publish` với OIDC và attestations bật.
5. Sau upload, kiểm trang release và PyPI Integrity API có provenance thật.

Repository: https://github.com/dangminhtai/motionkit2d

Workflow: `.github/workflows/publish.yml`. Tag v1.0.1 phải khớp package version
1.0.1; job build kiểm sdist/wheel, chạy tests bằng wheel đã cài, lưu log/report
trong artifact `verification`. Chỉ job publish có quyền `id-token: write`; không
truyền PIPI_APIKEY vào CI. GitHub environment là `pypi`.

Một workflow chưa chạy không chứng minh release có provenance. API token PyPI
không thay thế quyền quản trị GitHub hoặc đăng nhập quản lý PyPI để tạo Trusted Publisher.

Nguồn: [PyPI producing attestations](https://docs.pypi.org/attestations/producing-attestations/),
[Trusted Publisher setup](https://docs.pypi.org/trusted-publishers/adding-a-publisher/).
