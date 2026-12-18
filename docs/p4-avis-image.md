# Image API · rapport Trivy du 18 décembre 2026

Image locale `secmlops-api:p4-security` de digest
`sha256:58697d4853c5d68615a7236d839af5c66a527875680c43a6b93fe35d7e0e131a`.
Trivy 0.69.3 a signalé 91 occurrences. Les paquets qui partagent un même
avis, une même gravité et les mêmes versions sont regroupés. Les versions
indiquées par Trivy restent à tester. Suivi dans [SEC-07](p4-vulnerabilities.md).

| Niveau | Avis | Installée | Correction proposée | Paquets |
|---|---|---|---|---|
| CRITICAL | CVE-2025-15036 | 2.21.3 | 3.9.0rc0 | mlflow |
| CRITICAL | CVE-2025-15379 | 2.21.3 | 3.8.1 | mlflow |
| CRITICAL | CVE-2026-0545 | 2.21.3 | Non indiquée | mlflow |
| CRITICAL | CVE-2026-0596 | 2.21.3 | 3.9.0 | mlflow |
| CRITICAL | CVE-2026-2635 | 2.21.3 | 3.8.0rc0 | mlflow |
| CRITICAL | CVE-2026-2651 | 2.21.3 | 3.10.0 | mlflow |
| CRITICAL | CVE-2026-4035 | 2.21.3 | 3.11.0 | mlflow |
| HIGH | CVE-2024-1135 | 21.2.0 | 22.0.0 | gunicorn |
| HIGH | CVE-2024-37059 | 2.21.3 | Non indiquée | mlflow |
| HIGH | CVE-2024-6827 | 21.2.0 | 22.0.0 | gunicorn |
| HIGH | CVE-2025-10279 | 2.21.3 | 3.4.0rc0 | mlflow |
| HIGH | CVE-2025-11200 | 2.21.3 | 2.22.0rc0 | mlflow |
| HIGH | CVE-2025-11201 | 2.21.3 | 3.0.0, 2.22.4 | mlflow |
| HIGH | CVE-2025-14279 | 2.21.3 | 3.5.0 | mlflow |
| HIGH | CVE-2025-14287 | 2.21.3 | 3.8.0rc0 | mlflow |
| HIGH | CVE-2025-15031 | 2.21.3 | 3.9.0rc0 | mlflow |
| HIGH | CVE-2025-15381 | 2.21.3 | Non indiquée | mlflow |
| HIGH | CVE-2025-62727 | 0.46.2 | 0.49.1 | starlette |
| HIGH | CVE-2025-69720 | 6.5+20250216-2 | Non indiquée | libncursesw6, libtinfo6, ncurses-base, ncurses-bin |
| HIGH | CVE-2026-107494 | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | libssl3t64, openssl, openssl-provider-legacy |
| HIGH | CVE-2026-119373 | 3.46.1-7+deb13u2 | Non indiquée | libsqlite3-0 |
| HIGH | CVE-2026-119374 | 3.46.1-7+deb13u2 | Non indiquée | libsqlite3-0 |
| HIGH | CVE-2026-119379 | 3.46.1-7+deb13u2 | Non indiquée | libsqlite3-0 |
| HIGH | CVE-2026-119586 | 3.46.1-7+deb13u2 | Non indiquée | libsqlite3-0 |
| HIGH | CVE-2026-124709 | 3.5.9-1~deb13u1 | 3.5.10-1~deb13u1 | libssl3t64, openssl, openssl-provider-legacy |
| HIGH | CVE-2026-124851 | 1.5.7+dfsg-1 | 1.5.7+dfsg-1+deb13u1 | libzstd1 |
| HIGH | CVE-2026-136270 | 2.41-12+deb13u5 | 2.41-12+deb13u6 | libc-bin, libc6 |
| HIGH | CVE-2026-150246 | 1:4.17.4-2 | 1:4.17.5-0+deb13u1 | login.defs, passwd |
| HIGH | CVE-2026-16742 | 257.13-1~deb13u1 | Non indiquée | libsystemd0, libudev1 |
| HIGH | CVE-2026-2033 | 2.21.3 | 3.8.0rc0 | mlflow |
| HIGH | CVE-2026-2393 | 2.21.3 | 3.9.0 | mlflow |
| HIGH | CVE-2026-23949 | 5.3.0 | 6.1.0 | jaraco.context |
| HIGH | CVE-2026-24049 | 0.45.1 | 0.46.2 | wheel |
| HIGH | CVE-2026-25087 | 19.0.1 | 23.0.1 | pyarrow |
| HIGH | CVE-2026-2614 | 2.21.3 | 3.10.0 | mlflow |
| HIGH | CVE-2026-2652 | 2.21.3 | 3.11.0 | mlflow |
| HIGH | CVE-2026-4137 | 2.21.3 | 3.11.0 | mlflow |
| HIGH | CVE-2026-48818 | 0.46.2 | 1.1.0 | starlette |
| HIGH | CVE-2026-53995 | 2.21.3 | 3.18.0 | mlflow |
| HIGH | CVE-2026-54283 | 0.46.2 | 1.3.1 | starlette |
| HIGH | CVE-2026-54369 | 2.3.2-2+b1 | Non indiquée | libacl1 |
| HIGH | CVE-2026-76642 | 1:2.41.5-0+deb13u1 | Non indiquée | bsdutils |
| HIGH | CVE-2026-76642 | 1:4.16.0-2+really2.41.5-0+deb13u1 | Non indiquée | login |
| HIGH | CVE-2026-76642 | 2.41.5-0+deb13u1 | Non indiquée | libblkid1, liblastlog2-2, libmount1, libsmartcols1, libuuid1, mount, util-linux |
| HIGH | CVE-2026-78408 | 1:2.41.5-0+deb13u1 | Non indiquée | bsdutils |
| HIGH | CVE-2026-78408 | 1:4.16.0-2+really2.41.5-0+deb13u1 | Non indiquée | login |
| HIGH | CVE-2026-78408 | 2.41.5-0+deb13u1 | Non indiquée | libblkid1, liblastlog2-2, libmount1, libsmartcols1, libuuid1, mount, util-linux |
| HIGH | CVE-2026-78409 | 1:2.41.5-0+deb13u1 | Non indiquée | bsdutils |
| HIGH | CVE-2026-78409 | 1:4.16.0-2+really2.41.5-0+deb13u1 | Non indiquée | login |
| HIGH | CVE-2026-78409 | 2.41.5-0+deb13u1 | Non indiquée | libblkid1, liblastlog2-2, libmount1, libsmartcols1, libuuid1, mount, util-linux |
| HIGH | CVE-2026-78410 | 1:2.41.5-0+deb13u1 | Non indiquée | bsdutils |
| HIGH | CVE-2026-78410 | 1:4.16.0-2+really2.41.5-0+deb13u1 | Non indiquée | login |
| HIGH | CVE-2026-78410 | 2.41.5-0+deb13u1 | Non indiquée | libblkid1, liblastlog2-2, libmount1, libsmartcols1, libuuid1, mount, util-linux |
| HIGH | CVE-2026-8147 | 2.21.3 | 3.13.0rc0 | mlflow |
| HIGH | CVE-2026-91094 | 1.22.22 | Non indiquée | dpkg |
| HIGH | CVE-2026-9538 | 5.40.1-6+deb13u1 | Non indiquée | perl-base |
| HIGH | GHSA-gqvg-gmmx-x4hm | 2.21.3 | 3.15.0 | mlflow |
