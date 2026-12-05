Chấm tối đa năm cặp kế tiếp theo giao thức trong agent
`graphrag-evaluator`. Bắt đầu bằng `python -m evaluate.tools status`, lấy
`next_pending --n 5`, kiểm chứng ba đến năm tuyên bố ở mỗi vế bằng
`search_source`, rồi gọi `record_verdict` cho từng cặp. Không mở key, answers
hoặc results, không suy đoán nhãn điều kiện.
