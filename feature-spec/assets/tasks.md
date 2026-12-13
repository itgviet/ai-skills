# Execution Task Plan: [Tên tính năng]

**Mục tiêu:** <1 câu> · **Spec:** `requirements.md`, `design.md`

## Ràng buộc chung (chép nguyên văn từ spec)
- <Ví dụ: số tiền lưu là số nguyên đồng, tối đa 999.999.999>
- <Ví dụ: chỉ role `manager` được xóa đơn>

## Review Focus
| Loại input dễ gây lỗi | Task có test |
| :--- | :--- |
| <Ví dụ: hai thiết bị cùng sửa một đơn> | T-02 |

## Tracking Table
| Task ID | Tên task | Trạng thái | Checkpoint | Scope Lock (files) |
| :--- | :--- | :--- | :--- | :--- |
| T-01 | Setup schema & entities | ⏳ pending | Checkpoint 1 | `src/models/*` |
| T-02 | Implement API service | ⏳ pending | Checkpoint 1 | `src/services/*` |
| T-03 | Build UI screen & i18n | ⏳ pending | Checkpoint 2 | `src/ui/*`, `locales/*` |
| T-04 | Integration test | ⏳ pending | Checkpoint 3 | `tests/*` |

## Interfaces giữa các task
| Task | Nhận (từ task nào, signature) | Trả ra (signature) |
| :--- | :--- | :--- |
| T-02 | `Order` từ T-01 | `createOrder(input: OrderInput): Promise<Order>` |

## Ma trận truy vết kiểm thử
| AC | Task | Test / bằng chứng |
| :--- | :--- | :--- |
| AC-01 | T-02 | `tests/...` |

## Execution rules & commit strategy
- Làm theo thứ tự checkpoint; dừng báo cáo ở mỗi checkpoint.
- 1 task = 1 commit logic (`feat(scope): ...`).
- Chỉ sửa file trong Scope Lock; phát sinh file mới thì cập nhật spec trước.
- Ghi commit BASE và trạng thái từng task vào `progress.md` (xem SKILL.md, Giai đoạn 4).
