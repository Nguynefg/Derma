"""Phần hướng dẫn cho 40 bài ngoài da liễu (cùng cấu trúc với article_guides.GUIDES).

sites để trống: bộ lọc "vị trí trên cơ thể" của Thư viện chỉ dành cho tổn thương da.
Không kê thuốc, không ghi liều. Nội dung là tóm tắt tham khảo, cần được người có chuyên môn duyệt lại.
"""

EMERGENCY = "Gọi 115 hoặc tới cơ sở y tế gần nhất ngay."

GENERAL_GUIDES = {
    # --- Hô hấp ---
    "Asthma": dict(
        aka=["hen", "hen suyễn", "suyễn"],
        sites=[],
        doctor="Khó thở tăng, nói không thành câu, môi tím, thuốc cắt cơn không đỡ: " + EMERGENCY
        + " Khám định kỳ khi phải dùng thuốc cắt cơn thường xuyên hoặc thức giấc ban đêm vì ho, khò khè.",
        confused=[("Chronic obstructive pulmonary disease", "COPD hay ở người hút thuốc lâu năm, khó thở tăng dần, ít khi hết hẳn giữa các đợt"),
                  ("Bronchitis", "viêm phế quản thường sau cảm lạnh, ho đờm vài tuần rồi hết")],
        care="Tránh khói thuốc, bụi, lông thú hay chất đã biết gây cơn. Dùng thuốc dự phòng và bình xịt đúng kỹ thuật theo hướng dẫn của bác sĩ; có kế hoạch xử trí cơn hen viết sẵn.",
    ),
    "Chronic obstructive pulmonary disease": dict(
        aka=["COPD", "phổi tắc nghẽn", "bệnh phổi tắc nghẽn"],
        sites=[],
        doctor="Khó thở nặng hơn hẳn thường ngày, môi tím, lơ mơ: " + EMERGENCY
        + " Khám sớm khi đờm đổi màu, sốt hoặc ho tăng trong vài ngày.",
        confused=[("Asthma", "hen thường bắt đầu từ nhỏ, có cơn rồi hết, liên quan dị ứng"),
                  ("Heart failure", "suy tim kèm phù chân, khó thở khi nằm")],
        care="Bỏ thuốc lá là việc quan trọng nhất. Tiêm phòng cúm và phế cầu theo tư vấn, tập phục hồi chức năng hô hấp, dùng thuốc đều theo bác sĩ.",
    ),
    "Pneumonia": dict(
        aka=["viêm phổi", "sưng phổi"],
        sites=[],
        doctor="Khó thở, thở nhanh, đau ngực, lơ mơ, môi tím, hoặc người già, trẻ nhỏ sốt cao: " + EMERGENCY
        + " Mọi trường hợp nghi viêm phổi nên được khám trong ngày.",
        confused=[("Bronchitis", "viêm phế quản ho nhiều nhưng thường không sốt cao, không khó thở nhiều"),
                  ("Influenza", "cúm sốt, đau mỏi toàn thân; viêm phổi có thể là biến chứng của cúm")],
        care="Nghỉ ngơi, uống đủ nước, dùng thuốc theo đúng chỉ định và đủ ngày. Tái khám nếu không đỡ sau 2–3 ngày. Tiêm phòng cúm, phế cầu giúp giảm nguy cơ.",
    ),
    "Influenza": dict(
        aka=["cúm", "cúm mùa", "flu"],
        sites=[],
        doctor="Khó thở, đau ngực, lơ mơ, sốt cao không giảm sau 3 ngày, hoặc người già, có thai, có bệnh mạn tính: khám sớm.",
        confused=[("Pneumonia", "viêm phổi kèm khó thở, đau ngực, sốt kéo dài"),
                  ("Tonsillitis", "viêm amidan đau họng nhiều, ít đau mỏi toàn thân")],
        care="Nghỉ ngơi, uống nhiều nước, hạ sốt theo hướng dẫn. Ở nhà khi đang sốt, đeo khẩu trang, rửa tay. Tiêm phòng cúm hằng năm.",
    ),
    "Bronchitis": dict(
        aka=["viêm phế quản", "viêm cuống phổi"],
        sites=[],
        doctor="Ho quá 3 tuần, ho ra máu, khó thở, sốt cao hoặc đau ngực.",
        confused=[("Pneumonia", "viêm phổi sốt cao, khó thở, mệt nhiều"),
                  ("Asthma", "hen có khò khè, cơn khó thở lặp lại")],
        care="Phần lớn do virus và tự hết sau vài tuần; không tự dùng kháng sinh. Nghỉ ngơi, uống đủ nước, tránh khói thuốc.",
    ),
    # --- Tiêu hóa ---
    "Gastro-oesophageal reflux disease": dict(
        aka=["trào ngược", "trào ngược dạ dày"],
        sites=[],
        doctor="Nuốt khó, nuốt đau, nôn ra máu, phân đen, sụt cân; hoặc ợ nóng gần như mỗi ngày dù đã điều chỉnh ăn uống. Đau ngực mới cần cấp cứu, không tự coi là trào ngược.",
        confused=[("Stomach ulcer", "loét dạ dày đau bụng trên, liên quan bữa ăn"),
                  ("Coronary heart disease", "đau thắt ngực khi gắng sức, có thể lan tay trái, hàm")],
        care="Ăn bữa nhỏ, không nằm ngay sau ăn (chờ 2–3 giờ), kê cao đầu giường. Hạn chế rượu, cà phê, đồ béo, cay; bỏ thuốc lá, giảm cân nếu thừa cân.",
    ),
    "Irritable bowel syndrome": dict(
        aka=["ruột kích thích", "IBS", "đại tràng co thắt"],
        sites=[],
        doctor="Sụt cân, đi ngoài ra máu, thiếu máu, sốt, triệu chứng mới xuất hiện sau 50 tuổi, hoặc đau làm thức giấc ban đêm.",
        confused=[("Coeliac disease", "bệnh coeliac liên quan gluten, cần xét nghiệm máu"),
                  ("Gallstones", "sỏi mật đau thành cơn ở bụng trên bên phải")],
        care="Ghi nhật ký ăn uống để tìm thức ăn gây khó chịu, ăn đều bữa, uống đủ nước, vận động, giảm căng thẳng. Điều chỉnh chất xơ từ từ.",
    ),
    "Stomach ulcer": dict(
        aka=["loét dạ dày", "viêm loét dạ dày", "đau dạ dày", "loét tá tràng"],
        sites=[],
        doctor="Nôn ra máu, phân đen như bã cà phê, đau bụng dữ dội đột ngột: " + EMERGENCY
        + " Khám sớm khi đau kéo dài, sụt cân, nuốt khó.",
        confused=[("Gastro-oesophageal reflux disease", "trào ngược chủ yếu ợ nóng sau xương ức"),
                  ("Gallstones", "sỏi mật đau dưới sườn phải, sau bữa nhiều mỡ")],
        care="Không tự dùng thuốc giảm đau chống viêm kéo dài; bỏ thuốc lá, hạn chế rượu. Nếu có vi khuẩn H. pylori, điều trị đủ phác đồ theo bác sĩ.",
    ),
    "Gallstones": dict(
        aka=["sỏi mật", "sỏi túi mật"],
        sites=[],
        doctor="Đau bụng trên bên phải kéo dài nhiều giờ, sốt, vàng da, vàng mắt hoặc nước tiểu sẫm: cần khám ngay.",
        confused=[("Stomach ulcer", "loét dạ dày đau vùng thượng vị, liên quan bữa ăn"),
                  ("Kidney stones", "sỏi thận đau hông lưng lan xuống bẹn")],
        care="Sỏi không gây triệu chứng thường chỉ cần theo dõi. Ăn bữa đều, giảm đồ nhiều mỡ, giảm cân từ từ (giảm quá nhanh làm dễ tạo sỏi).",
    ),
    "Coeliac disease": dict(
        aka=["celiac", "không dung nạp gluten", "bệnh celiac"],
        sites=[],
        doctor="Tiêu chảy kéo dài, sụt cân, thiếu máu, trẻ chậm lớn. Làm xét nghiệm khi vẫn đang ăn gluten; bỏ gluten trước khi xét nghiệm có thể làm kết quả sai.",
        confused=[("Irritable bowel syndrome", "ruột kích thích không làm tổn thương ruột, xét nghiệm bình thường")],
        care="Sau khi được chẩn đoán: ăn hoàn toàn không gluten (lúa mì, lúa mạch, lúa mạch đen) suốt đời, đọc kỹ nhãn thực phẩm; nên được chuyên gia dinh dưỡng hướng dẫn.",
    ),
    # --- Tim mạch ---
    "High blood pressure": dict(
        aka=["cao huyết áp", "huyết áp cao", "tăng áp"],
        sites=[],
        doctor="Huyết áp rất cao kèm đau đầu dữ dội, đau ngực, khó thở, yếu tay chân, nói khó, nhìn mờ: " + EMERGENCY
        + " Người lớn nên đo huyết áp ít nhất mỗi năm một lần.",
        confused=[("Coronary heart disease", "bệnh mạch vành gây đau ngực; tăng huyết áp là yếu tố nguy cơ của nó")],
        care="Ăn nhạt, nhiều rau quả, giảm cân nếu thừa cân, vận động đều, hạn chế rượu, bỏ thuốc lá. Đo huyết áp tại nhà; nếu đã dùng thuốc thì không tự ngừng khi thấy chỉ số ổn.",
    ),
    "Coronary heart disease": dict(
        aka=["thiếu máu cơ tim", "bệnh động mạch vành", "đau thắt ngực"],
        sites=[],
        doctor="Đau ngực kéo dài trên vài phút, lan ra tay, hàm, lưng, kèm vã mồ hôi, khó thở: " + EMERGENCY
        + " Đau ngực khi gắng sức, hết khi nghỉ cũng cần khám sớm.",
        confused=[("Gastro-oesophageal reflux disease", "trào ngược rát sau xương ức, liên quan bữa ăn, nằm"),
                  ("Heart failure", "suy tim chủ yếu khó thở, phù chân")],
        care="Bỏ thuốc lá, kiểm soát huyết áp, đường huyết, mỡ máu; vận động theo tư vấn, ăn nhiều rau, ít mỡ động vật. Dùng thuốc đều, không tự ngừng.",
    ),
    "Heart failure": dict(
        aka=["suy tim"],
        sites=[],
        doctor="Khó thở khi nghỉ, phải ngồi dậy để thở, đau ngực, ngất: " + EMERGENCY
        + " Tăng hơn 2 kg trong 2–3 ngày hoặc phù tăng nhanh: báo bác sĩ sớm.",
        confused=[("Chronic obstructive pulmonary disease", "COPD khó thở kèm ho đờm, ít phù chân"),
                  ("Deep vein thrombosis", "huyết khối thường sưng đau một bên chân")],
        care="Cân mỗi sáng để phát hiện giữ nước, ăn nhạt, uống nước theo lượng bác sĩ dặn, dùng thuốc đều, vận động nhẹ phù hợp sức.",
    ),
    "Atrial fibrillation": dict(
        aka=["rung nhĩ", "loạn nhịp tim"],
        sites=[],
        doctor="Đau ngực, khó thở, ngất, hoặc dấu hiệu đột quỵ (méo miệng, yếu nửa người, nói khó): " + EMERGENCY
        + " Tim đập không đều mới phát hiện cần khám và ghi điện tim.",
        confused=[("Overactive thyroid", "cường giáp gây tim nhanh, run tay, sụt cân; có thể gây rung nhĩ")],
        care="Dùng thuốc chống đông, kiểm soát nhịp đúng chỉ định nếu được kê; hạn chế rượu, cà phê; kiểm soát huyết áp; khám định kỳ.",
    ),
    "Deep vein thrombosis": dict(
        aka=["huyết khối tĩnh mạch", "cục máu đông ở chân", "tắc tĩnh mạch"],
        sites=[],
        doctor="Đau ngực, khó thở đột ngột, ho ra máu: " + EMERGENCY
        + " Sưng, đau, nóng một bên chân cần khám trong ngày.",
        confused=[("Cellulitis", "viêm mô tế bào đỏ nóng trên da, thường kèm sốt"),
                  ("Heart failure", "suy tim thường phù cả hai chân")],
        care="Dùng thuốc chống đông đúng chỉ định. Khi ngồi lâu (đi máy bay, ô tô), đứng dậy đi lại, cử động cổ chân, uống đủ nước.",
    ),
    # --- Nội tiết ---
    "Type 1 diabetes": dict(
        aka=["tiểu đường típ 1", "tiểu đường type 1", "đái tháo đường type 1"],
        sites=[],
        doctor="Nôn, đau bụng, thở nhanh, hơi thở mùi trái cây, lơ mơ: " + EMERGENCY
        + " Trẻ khát nhiều, tiểu nhiều, sụt cân nhanh cần xét nghiệm đường huyết ngay.",
        confused=[("Type 2 diabetes", "típ 2 thường ở người lớn, thừa cân, tiến triển chậm")],
        care="Dùng insulin suốt đời theo hướng dẫn, tự đo đường huyết, biết nhận biết và xử trí hạ đường huyết, khám mắt, thận, bàn chân định kỳ.",
    ),
    "Type 2 diabetes": dict(
        aka=["tiểu đường", "tiểu đường típ 2", "tiểu đường type 2"],
        sites=[],
        doctor="Khát nhiều, tiểu nhiều, mệt, lơ mơ, đường huyết rất cao; hoặc vết loét bàn chân lâu lành: khám sớm. Hạ đường huyết kèm lú lẫn: " + EMERGENCY,
        confused=[("Type 1 diabetes", "típ 1 thường khởi phát sớm, sụt cân nhanh, cần insulin ngay")],
        care="Ăn giảm đường, tinh bột tinh chế; vận động ít nhất 150 phút mỗi tuần; giảm cân nếu thừa cân; dùng thuốc đều, khám mắt, thận, bàn chân định kỳ.",
    ),
    "Underactive thyroid": dict(
        aka=["suy giáp", "thiểu năng tuyến giáp", "nhược giáp"],
        sites=[],
        doctor="Mệt kéo dài, tăng cân, sợ lạnh, táo bón, da khô không rõ lý do; phụ nữ có thai hoặc định có thai có bệnh tuyến giáp.",
        confused=[("Overactive thyroid", "cường giáp ngược lại: sụt cân, sợ nóng, tim nhanh")],
        care="Uống hormone tuyến giáp đúng giờ, lúc đói, theo liều bác sĩ chỉnh; xét nghiệm định kỳ để chỉnh liều, không tự ngừng.",
    ),
    "Overactive thyroid": dict(
        aka=["cường giáp", "Basedow", "bướu cổ lồi mắt"],
        sites=[],
        doctor="Tim đập rất nhanh, sốt, lú lẫn, khó thở: " + EMERGENCY
        + " Run tay, sụt cân, hồi hộp, lồi mắt cần khám nội tiết.",
        confused=[("Underactive thyroid", "suy giáp ngược lại: tăng cân, sợ lạnh, chậm chạp"),
                  ("Atrial fibrillation", "rung nhĩ tim đập không đều; có thể do cường giáp")],
        care="Dùng thuốc và tái khám đúng hẹn; bỏ thuốc lá (làm bệnh mắt nặng hơn); báo bác sĩ khi sốt, đau họng trong lúc dùng thuốc kháng giáp.",
    ),
    "Obesity": dict(
        aka=["béo phì", "thừa cân"],
        sites=[],
        doctor="Ngáy to, ngưng thở khi ngủ, đau khớp, khó thở khi gắng sức, hoặc muốn được hỗ trợ giảm cân có theo dõi y tế.",
        confused=[("Underactive thyroid", "suy giáp có thể gây tăng cân, kèm mệt, sợ lạnh")],
        care="Giảm cân từ từ, khoảng 0,5–1 kg mỗi tuần: ăn nhiều rau, giảm đồ ngọt, đồ chiên; vận động đều; ngủ đủ. Kiểm tra huyết áp, đường huyết, mỡ máu.",
    ),
    # --- Thần kinh ---
    "Migraine": dict(
        aka=["đau nửa đầu", "thiên đầu thống"],
        sites=[],
        doctor="Đau đầu đột ngột dữ dội nhất từ trước tới nay, kèm sốt, cứng gáy, yếu tay chân, nói khó, lú lẫn: " + EMERGENCY
        + " Cơn đau thay đổi tính chất hoặc dùng thuốc giảm đau trên 10 ngày mỗi tháng: khám.",
        confused=[("Tension headache", "đau đầu căng thẳng như siết hai bên, không buồn nôn"),
                  ("Sinusitis", "viêm xoang đau, nặng vùng mặt, kèm nghẹt mũi")],
        care="Ghi nhật ký cơn đau để tìm yếu tố kích phát (thiếu ngủ, bỏ bữa, căng thẳng); ngủ và ăn đều giờ; nằm nghỉ chỗ tối, yên tĩnh khi lên cơn.",
    ),
    "Tension headache": dict(
        aka=["đau đầu căng thẳng", "đau đầu do căng thẳng"],
        sites=[],
        doctor="Đau đầu mới sau 50 tuổi, đau tăng dần, kèm sốt, nôn, yếu tay chân, nhìn mờ, hoặc đau gần như hằng ngày.",
        confused=[("Migraine", "migraine đau một bên, theo nhịp mạch, buồn nôn, sợ ánh sáng")],
        care="Nghỉ ngơi, thư giãn cơ cổ vai, ngủ đủ, uống đủ nước, giảm thời gian nhìn màn hình. Không dùng thuốc giảm đau quá thường xuyên.",
    ),
    "Epilepsy": dict(
        aka=["động kinh", "kinh phong"],
        sites=[],
        doctor="Cơn co giật kéo dài trên 5 phút, cơn này nối cơn kia, bị thương, khó thở sau cơn, hoặc cơn co giật lần đầu: " + EMERGENCY,
        confused=[("Migraine", "migraine có thể có tiền triệu nhìn, không mất ý thức")],
        care="Uống thuốc đều, không tự ngừng; ngủ đủ, tránh rượu. Người xung quanh: đặt người bệnh nằm nghiêng, không cho gì vào miệng, ghi thời gian cơn.",
    ),
    "Parkinson's disease": dict(
        aka=["Parkinson", "liệt rung"],
        sites=[],
        doctor="Run khi nghỉ, cử động chậm, cứng người, đi lại khó; hoặc người đang điều trị bị ngã, ảo giác, khó nuốt.",
        confused=[("Overactive thyroid", "cường giáp run nhanh, nhỏ, khi đưa tay ra")],
        care="Uống thuốc đúng giờ, tập vận động, thăng bằng, vật lý trị liệu; sắp xếp nhà cửa chống ngã.",
    ),
    "Peripheral neuropathy": dict(
        aka=["viêm đa dây thần kinh", "tổn thương thần kinh ngoại biên"],
        sites=[],
        doctor="Yếu tay chân tăng nhanh trong vài ngày, khó thở: " + EMERGENCY
        + " Tê bì kéo dài, vết loét bàn chân không đau, hoặc người có đái tháo đường bị tê chân: khám.",
        confused=[("Type 2 diabetes", "đái tháo đường là nguyên nhân thường gặp nhất của tê chân")],
        care="Kiểm soát nguyên nhân (đường huyết, rượu, thiếu vitamin). Kiểm tra bàn chân mỗi ngày, đi giày vừa, cẩn thận với nước nóng vì giảm cảm giác.",
    ),
    # --- Cơ xương khớp ---
    "Osteoarthritis": dict(
        aka=["thoái hóa khớp", "thoái hóa khớp gối", "khớp thoái hóa"],
        sites=[],
        doctor="Khớp sưng nóng đỏ, sốt, đau đột ngột dữ dội, không đứng hoặc đi được, hoặc đau làm mất ngủ.",
        confused=[("Rheumatoid arthritis", "viêm khớp dạng thấp cứng khớp buổi sáng trên 1 giờ, sưng nhiều khớp nhỏ hai bên"),
                  ("Gout", "gút cơn sưng đau dữ dội, thường ngón chân cái")],
        care="Giảm cân nếu thừa cân, tập mạnh cơ quanh khớp, vận động nhẹ đều (đi bộ, bơi). Không tự tiêm thuốc vào khớp hay dùng thuốc giảm đau kéo dài khi chưa hỏi bác sĩ.",
    ),
    "Rheumatoid arthritis": dict(
        aka=["thấp khớp", "viêm khớp dạng thấp"],
        sites=[],
        doctor="Sưng đau nhiều khớp nhỏ ở bàn tay, cổ tay hai bên kéo dài trên vài tuần, cứng khớp buổi sáng: khám sớm để điều trị kịp, tránh biến dạng khớp.",
        confused=[("Osteoarthritis", "thoái hóa khớp đau khi vận động, cứng khớp sáng ngắn"),
                  ("Gout", "gút từng cơn, thường một khớp")],
        care="Điều trị sớm và đều theo bác sĩ chuyên khoa, xét nghiệm theo dõi; tập vận động khớp, bỏ thuốc lá.",
    ),
    "Gout": dict(
        aka=["gút", "thống phong", "gout"],
        sites=[],
        doctor="Khớp sưng nóng kèm sốt cần khám ngay để loại trừ nhiễm trùng khớp. Cơn gút lần đầu hoặc tái phát nhiều lần: khám để được điều trị hạ axit uric.",
        confused=[("Osteoarthritis", "thoái hóa khớp đau âm ỉ, tăng khi vận động"),
                  ("Cellulitis", "viêm mô tế bào đỏ nóng trên da, không chỉ ở khớp")],
        care="Hạn chế rượu bia (nhất là bia), nội tạng, hải sản, đồ uống nhiều đường; uống đủ nước; giảm cân từ từ. Dùng thuốc hạ axit uric đều nếu được kê.",
    ),
    "Osteoporosis": dict(
        aka=["loãng xương", "xốp xương"],
        sites=[],
        doctor="Gãy xương sau va chạm nhẹ, đau lưng đột ngột, giảm chiều cao; phụ nữ sau mãn kinh hoặc người dùng corticoid lâu nên được đánh giá nguy cơ.",
        confused=[("Osteoarthritis", "thoái hóa khớp gây đau khớp; loãng xương thường không đau cho tới khi gãy")],
        care="Ăn đủ canxi, vitamin D (sữa, cá, rau xanh, nắng sớm), tập chịu lực, bỏ thuốc lá, hạn chế rượu, phòng té ngã trong nhà.",
    ),
    "Ankylosing spondylitis": dict(
        aka=["viêm cột sống dính khớp", "dính khớp cột sống"],
        sites=[],
        doctor="Đau lưng kéo dài trên 3 tháng ở người dưới 45 tuổi, cứng lưng buổi sáng, đỡ khi vận động; hoặc mắt đỏ đau, nhìn mờ.",
        confused=[("Osteoarthritis", "thoái hóa đau lưng tăng khi vận động, đỡ khi nghỉ")],
        care="Tập thể dục, giữ tư thế thẳng, bơi lội; bỏ thuốc lá; điều trị theo bác sĩ cơ xương khớp.",
    ),
    # --- Thận & tiết niệu ---
    "Cystitis": dict(
        aka=["viêm bàng quang", "nhiễm trùng tiểu", "nhiễm khuẩn tiết niệu"],
        sites=[],
        doctor="Sốt, rét run, đau hông lưng, nôn (có thể đã lên thận); tiểu ra máu; nam giới, phụ nữ có thai, trẻ em bị tiểu buốt: khám sớm.",
        confused=[("Kidney infection", "nhiễm trùng thận có sốt, đau hông lưng"),
                  ("Kidney stones", "sỏi thận đau quặn lan xuống bẹn")],
        care="Uống đủ nước, không nhịn tiểu, đi tiểu sau quan hệ, vệ sinh từ trước ra sau. Kháng sinh chỉ dùng khi bác sĩ chỉ định.",
    ),
    "Kidney stones": dict(
        aka=["sỏi thận", "sỏi tiết niệu", "sỏi niệu quản"],
        sites=[],
        doctor="Đau quặn dữ dội không giảm, sốt, rét run, nôn nhiều, bí tiểu: cần khám ngay.",
        confused=[("Kidney infection", "nhiễm trùng thận đau âm ỉ kèm sốt"),
                  ("Gallstones", "sỏi mật đau bụng trên bên phải")],
        care="Uống nhiều nước để nước tiểu trong, ăn bớt mặn, hạn chế nội tạng; chế độ ăn cụ thể tùy loại sỏi, nên hỏi bác sĩ.",
    ),
    "Chronic kidney disease": dict(
        aka=["suy thận", "suy thận mạn", "bệnh thận mạn tính"],
        sites=[],
        doctor="Phù tăng, khó thở, tiểu rất ít, buồn nôn, ngứa, lơ mơ: khám ngay. Người có đái tháo đường, tăng huyết áp nên xét nghiệm chức năng thận hằng năm.",
        confused=[("Heart failure", "suy tim cũng gây phù và khó thở")],
        care="Kiểm soát huyết áp, đường huyết; ăn nhạt; không tự dùng thuốc giảm đau, thuốc nam; hỏi bác sĩ về lượng đạm và nước phù hợp.",
    ),
    "Kidney infection": dict(
        aka=["viêm thận bể thận", "nhiễm trùng thận"],
        sites=[],
        doctor="Đây là tình trạng cần khám trong ngày. Lơ mơ, thở nhanh, tụt huyết áp, nôn không uống được: " + EMERGENCY,
        confused=[("Cystitis", "viêm bàng quang tiểu buốt nhưng không sốt cao, không đau hông lưng"),
                  ("Kidney stones", "sỏi thận đau quặn, có thể không sốt")],
        care="Dùng kháng sinh đủ ngày theo chỉ định, uống đủ nước, nghỉ ngơi; tái khám nếu không hạ sốt sau 2 ngày.",
    ),
    "Urinary incontinence": dict(
        aka=["tiểu không tự chủ", "són tiểu", "rỉ nước tiểu"],
        sites=[],
        doctor="Tiểu ra máu, đau khi tiểu, bí tiểu, tê vùng mông, yếu chân, hoặc són tiểu ảnh hưởng sinh hoạt.",
        confused=[("Cystitis", "viêm bàng quang gây mắc tiểu gấp, kèm tiểu buốt")],
        care="Tập cơ sàn chậu (bài tập Kegel) đều đặn, giảm cân, hạn chế cà phê, rượu, tập đi tiểu theo giờ. Bác sĩ có thể hướng dẫn thêm cách điều trị.",
    ),
    # --- Tai mũi họng ---
    "Sinusitis": dict(
        aka=["viêm xoang", "xoang"],
        sites=[],
        doctor="Sưng đỏ quanh mắt, nhìn mờ, nhìn đôi, đau đầu dữ dội, cứng gáy: " + EMERGENCY
        + " Triệu chứng trên 10 ngày không đỡ hoặc nặng lên sau khi đã đỡ: khám.",
        confused=[("Hay fever", "viêm mũi dị ứng hắt hơi, ngứa mũi, theo mùa"),
                  ("Migraine", "migraine đau đầu từng cơn, không nghẹt mũi")],
        care="Rửa mũi nước muối sinh lý, xông hơi ấm, uống đủ nước, nghỉ ngơi. Phần lớn tự hết; không tự dùng kháng sinh.",
    ),
    "Tonsillitis": dict(
        aka=["viêm amidan", "viêm họng amidan"],
        sites=[],
        doctor="Khó thở, chảy nước dãi, không nuốt được, há miệng hạn chế, sưng một bên họng: cần khám ngay. Sốt cao kéo dài trên 3 ngày: khám.",
        confused=[("Influenza", "cúm đau mỏi toàn thân, ho"),
                  ("Hand, foot and mouth disease", "tay chân miệng có loét miệng kèm ban ở tay chân")],
        care="Uống nhiều nước, ăn mềm, súc họng nước muối, nghỉ ngơi. Kháng sinh chỉ dùng khi bác sĩ xác định do vi khuẩn.",
    ),
    "Ear infection": dict(
        aka=["viêm tai giữa", "viêm tai"],
        sites=[],
        doctor="Sưng đỏ sau tai, sốt cao, đau đầu, cứng gáy, yếu cơ mặt; chảy mủ tai; trẻ dưới 6 tháng sốt, đau tai: khám ngay.",
        confused=[("Tonsillitis", "viêm amidan có thể gây đau lan lên tai")],
        care="Nhiều trường hợp tự đỡ sau 2–3 ngày. Không nhỏ thuốc hay chất lạ vào tai khi chưa được khám, giữ tai khô.",
    ),
    "Labyrinthitis and vestibular neuritis": dict(
        aka=["rối loạn tiền đình", "viêm tiền đình"],
        sites=[],
        doctor="Chóng mặt kèm méo miệng, yếu tay chân, nói khó, nhìn đôi, đau đầu dữ dội: " + EMERGENCY
        + " Giảm thính lực đột ngột: khám trong 1–2 ngày.",
        confused=[("Migraine", "migraine tiền đình có cơn chóng mặt kèm đau đầu")],
        care="Nằm nghỉ chỗ yên tĩnh khi chóng mặt nặng, đứng dậy từ từ, đề phòng ngã. Khi đỡ, đi lại dần để não thích nghi; bài tập tiền đình theo hướng dẫn.",
    ),
    "Hay fever": dict(
        aka=["viêm mũi dị ứng", "dị ứng phấn hoa", "sổ mũi dị ứng"],
        sites=[],
        doctor="Khò khè, khó thở (có thể kèm hen); triệu chứng ảnh hưởng giấc ngủ, học tập, làm việc dù đã tránh tác nhân.",
        confused=[("Sinusitis", "viêm xoang đau, nặng vùng mặt, nước mũi đục"),
                  ("Influenza", "cúm có sốt, đau mỏi")],
        care="Tránh tác nhân dị ứng (phấn hoa, bụi, lông thú), đóng cửa khi nhiều phấn hoa, rửa mũi nước muối, thay quần áo khi về nhà.",
    ),
}

GENERAL_CONTAGIOUS = {
    "Influenza": "Lây qua giọt bắn khi ho, hắt hơi và tay chạm vào bề mặt có virus; lây mạnh nhất trong vài ngày đầu.",
    "Pneumonia": "Bản thân viêm phổi không lây như một bệnh, nhưng vi khuẩn, virus gây bệnh có thể lây qua giọt bắn.",
    "Bronchitis": "Viêm phế quản do virus có thể lây qua giọt bắn như cảm lạnh; viêm phế quản mạn thì không lây.",
    "Tonsillitis": "Virus hoặc vi khuẩn gây viêm amidan lây qua giọt bắn, nước bọt và đồ dùng chung.",
    "Sinusitis": "Viêm xoang không lây, nhưng cảm lạnh đi trước nó thì có thể lây.",
    "Ear infection": "Viêm tai không lây, nhưng cảm lạnh đi kèm thì có thể lây.",
    "Stomach ulcer": "Vết loét không lây; vi khuẩn H. pylori, một nguyên nhân thường gặp, có thể lây qua ăn uống chung.",
    "Labyrinthitis and vestibular neuritis": "Không lây; nếu khởi phát sau cảm cúm thì virus đó có thể lây.",
}
GENERAL_NOT_CONTAGIOUS = set(GENERAL_GUIDES) - set(GENERAL_CONTAGIOUS)
