# Báo cáo đánh giá GraphRAG

## Khác biệt thiết lập so với bài báo

| Hạng mục | Thực nghiệm này | Bài báo hoặc ghi chú |
|---|---|---|
| Quy mô dữ liệu | 5 tài liệu, 126 chunk | Bài báo dùng bộ Podcast và News; số liệu bảng tham chiếu chưa xác minh (verified=false) |
| Mô hình sinh | Câu trả lời đã lưu; cấu hình hiện tại là qwen2.5:3b, metadata mô hình từng câu chưa có | GPT-4 theo ghi chú dự án, chưa xác minh PDF |
| Ngôn ngữ | Tiếng Anh | Bản chép lời và câu hỏi tiếng Anh |
| Số câu hỏi | 30 câu trong bộ câu hỏi hiện có | 125 câu mỗi tập theo ghi chú dự án, chưa xác minh PDF |
| Người tạo câu hỏi | Công cụ sinh tự động của dự án, chưa được người duyệt (30 câu trong tệp câu hỏi) | Không khẳng định đây là câu do Copilot sinh |

Quy mô, mô hình và số câu trong cột bài báo được ghi để nêu khác biệt, không phải đối chiếu đã xác minh. Cấu hình mô hình không xác nhận nguồn gốc của từng câu trả lời.


Đánh giá này không dùng giám khảo và không đưa ra kết luận chất lượng như Thí nghiệm 2 của bài. Các chỉ số ở Bảng C là chỉ số thay thế, không đo chất lượng câu trả lời.

Câu trả lời bị loại do trường error khác rỗng: {'ss': 0, 'c0': 0, 'c1': 0, 'c2': 0, 'c3': 0}. Điều kiện thiếu tệp: không có.

compare_cheap không sinh câu trả lời. Độ đa dạng câu dùng embedding bge-m3. llm_calls và seconds là số liệu lưu cùng câu trả lời, không phải lệnh phát sinh trong lần đo này.

Độ lệch chuẩn là độ lệch chuẩn mẫu, tính với ddof=1. Thực thể được khớp không phân biệt hoa thường và theo ranh giới từ; số thực thể trên 100 từ dùng số từ của chính câu trả lời. Câu được tách theo dấu chấm, chấm hỏi và chấm than; độ đa dạng là khoảng cách cosine trung bình của mọi cặp câu trong cùng câu trả lời.

## Bảng A. Quy mô đồ thị và token báo cáo

Token nguồn được đếm bằng `data.src.tokens.count_tokens` trên từng chunk trong `chunks_paper600.jsonl`; phương thức: data.src.tokens.count_tokens, ước lượng ceil(số ký tự / 4), do thiếu tiktoken.

| Số đo | Thực nghiệm | Bài báo podcast |
|---|---:|---:|
| Số chunk nguồn | 126 | Không nêu ở dòng này |
| Tổng token chunk nguồn | 75325 | 1014611 |
| Số nút Neo4j | 693 | Không có số liệu tương ứng |
| Quan hệ RELATED | 83 | Không có số liệu tương ứng |
| Thực thể Neo4j | 361 | Không có số liệu tương ứng |
| RELATED trên mỗi nút | 0.120 | Không có số liệu tương ứng |
| Bài báo podcast TS: cộng đồng / token nguồn | Không có số liệu tương ứng | 1669 / 1014611 |
| C0: cộng đồng / token báo cáo / tỉ lệ token nguồn | 14 / 6613 / 0.088 | 34 / 26657 / 0.026 |
| C1: cộng đồng / token báo cáo / tỉ lệ token nguồn | 40 / 16106 / 0.214 | 367 / 225756 / 0.222 |
| C2: cộng đồng / token báo cáo / tỉ lệ token nguồn | 69 / 26626 / 0.353 | 969 / 565720 / 0.558 |
| C3: cộng đồng / token báo cáo / tỉ lệ token nguồn | 78 / 29146 / 0.387 | 1310 / 746100 / 0.735 |

Cảnh báo: số liệu bài báo được giữ nguyên từ tham chiếu chưa xác minh, `verified=false`.

## Bảng B. Chi phí và độ dài câu trả lời

| Điều kiện | Số đo | n | Trung bình | Độ lệch chuẩn |
|---|---|---:|---:|---:|
| ss | Token ngữ cảnh | 30 | 6572.467 | 106.514 |
| ss | Số lệnh mô hình sinh | 30 | 2.000 | 0.000 |
| ss | Thời gian (giây) | 30 | 22.677 | 35.458 |
| ss | Số từ câu trả lời | 30 | 220.333 | 67.523 |
| c0 | Token ngữ cảnh | 30 | 6186.000 | 0.000 |
| c0 | Số lệnh mô hình sinh | 30 | 2.000 | 0.000 |
| c0 | Thời gian (giây) | 30 | 5.149 | 6.665 |
| c0 | Số từ câu trả lời | 30 | 82.833 | 26.537 |
| c1 | Token ngữ cảnh | 30 | 14938.000 | 0.000 |
| c1 | Số lệnh mô hình sinh | 30 | 4.000 | 0.000 |
| c1 | Thời gian (giây) | 30 | 15.296 | 24.697 |
| c1 | Số từ câu trả lời | 30 | 58.833 | 27.428 |
| c2 | Token ngữ cảnh | 30 | 24662.000 | 0.000 |
| c2 | Số lệnh mô hình sinh | 30 | 5.000 | 0.000 |
| c2 | Thời gian (giây) | 30 | 29.104 | 34.301 |
| c2 | Số từ câu trả lời | 30 | 99.767 | 96.692 |
| c3 | Token ngữ cảnh | 30 | 26898.000 | 0.000 |
| c3 | Số lệnh mô hình sinh | 30 | 6.000 | 0.000 |
| c3 | Thời gian (giây) | 30 | 45.566 | 110.528 |
| c3 | Số từ câu trả lời | 30 | 62.333 | 19.547 |

## Bảng C. Chỉ số thay thế, không phải kết luận như Thí nghiệm 2

| Điều kiện | Chỉ số | n | Trung bình | Độ lệch chuẩn |
|---|---|---:|---:|---:|
| ss | Thực thể khác nhau được nhắc | 30 | 5.333 | 3.032 |
| ss | Thực thể khác nhau trên 100 từ | 30 | 2.436 | 1.329 |
| ss | Số câu | 30 | 10.833 | 5.995 |
| ss | Khoảng cách cosine trung bình giữa câu | 30 | 0.410 | 0.042 |
| c0 | Thực thể khác nhau được nhắc | 30 | 0.700 | 0.702 |
| c0 | Thực thể khác nhau trên 100 từ | 30 | 0.847 | 0.952 |
| c0 | Số câu | 30 | 3.467 | 1.252 |
| c0 | Khoảng cách cosine trung bình giữa câu | 28 | 0.322 | 0.063 |
| c1 | Thực thể khác nhau được nhắc | 30 | 2.333 | 2.631 |
| c1 | Thực thể khác nhau trên 100 từ | 30 | 3.330 | 3.167 |
| c1 | Số câu | 30 | 2.633 | 1.066 |
| c1 | Khoảng cách cosine trung bình giữa câu | 29 | 0.422 | 0.082 |
| c2 | Thực thể khác nhau được nhắc | 30 | 4.300 | 4.316 |
| c2 | Thực thể khác nhau trên 100 từ | 30 | 4.095 | 3.225 |
| c2 | Số câu | 30 | 4.033 | 3.409 |
| c2 | Khoảng cách cosine trung bình giữa câu | 29 | 0.393 | 0.105 |
| c3 | Thực thể khác nhau được nhắc | 30 | 2.700 | 3.007 |
| c3 | Thực thể khác nhau trên 100 từ | 30 | 3.856 | 3.695 |
| c3 | Số câu | 30 | 2.800 | 0.761 |
| c3 | Khoảng cách cosine trung bình giữa câu | 30 | 0.411 | 0.096 |

Kiểm định Wilcoxon signed-rank hai phía so với ss, chỉ trên câu hỏi còn đủ ở cả hai điều kiện. Hiệu chỉnh Holm áp dụng chung cho toàn bộ phép so sánh. Cỡ hiệu ứng là rank-biserial; dấu dương biểu thị giá trị chỉ số cao hơn ở điều kiện đồ thị, không biểu thị chất lượng.

| Điều kiện | Chỉ số | n cặp | W | p | p Holm | Rank-biserial |
|---|---|---:|---:|---:|---:|---:|
| c0 | Thực thể khác nhau được nhắc | 30 | 1.500 | <0.001 | <0.001 | -0.993 |
| c0 | Thực thể khác nhau trên 100 từ | 30 | 42.500 | <0.001 | <0.001 | -0.817 |
| c0 | Số câu | 30 | 0.000 | <0.001 | <0.001 | -1.000 |
| c0 | Khoảng cách cosine trung bình giữa câu | 28 | 26.000 | <0.001 | <0.001 | -0.872 |
| c1 | Thực thể khác nhau được nhắc | 30 | 40.500 | <0.001 | 0.003 | -0.786 |
| c1 | Thực thể khác nhau trên 100 từ | 30 | 166.000 | 0.265 | 1.000 | 0.237 |
| c1 | Số câu | 30 | 0.000 | <0.001 | <0.001 | -1.000 |
| c1 | Khoảng cách cosine trung bình giữa câu | 29 | 173.000 | 0.347 | 1.000 | 0.205 |
| c2 | Thực thể khác nhau được nhắc | 30 | 124.000 | 0.189 | 0.946 | -0.293 |
| c2 | Thực thể khác nhau trên 100 từ | 30 | 107.000 | 0.017 | 0.118 | 0.508 |
| c2 | Số câu | 30 | 24.000 | <0.001 | <0.001 | -0.897 |
| c2 | Khoảng cách cosine trung bình giữa câu | 29 | 184.000 | 0.481 | 1.000 | -0.154 |
| c3 | Thực thể khác nhau được nhắc | 30 | 79.500 | 0.003 | 0.022 | -0.634 |
| c3 | Thực thể khác nhau trên 100 từ | 30 | 157.000 | 0.124 | 0.745 | 0.325 |
| c3 | Số câu | 30 | 0.000 | <0.001 | <0.001 | -1.000 |
| c3 | Khoảng cách cosine trung bình giữa câu | 30 | 207.000 | 0.612 | 1.000 | 0.110 |

## Hình

![Token ngữ cảnh theo điều kiện](figures/context_tokens.png)

![Thực thể được nhắc theo điều kiện](figures/entity_mentions.png)

Ví dụ định tính theo quy tắc cố định được lưu tại [qualitative_examples.md](qualitative_examples.md).

Số đo mô tả dữ liệu đã chạy. Mọi giải thích nguyên nhân là suy luận, không phải kết quả đo.


## Hạn chế

Nhóm không thực hiện đánh giá chất lượng bằng giám khảo vì thiếu thời gian và tài nguyên. Các chỉ số thay thế không đo chất lượng câu trả lời. Bộ câu hỏi được sinh tự động và chưa được người duyệt. Số liệu bài báo chưa được xác minh với PDF.

Hình 2 của bài báo chưa có số liệu trong nguồn hiện có. Nhóm cần tự đối chiếu PDF nếu muốn điền thêm. Số liệu ở đây là số đo; mọi giải thích nguyên nhân là suy luận của nhóm.
