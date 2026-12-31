"""Tạo các chỉ mục còn thiếu trong CSDL đã có sẵn; CSDL mới được tạo kèm chỉ mục khai báo ở models.py."""
from sqlalchemy import inspect, text

from app.database.models import Base

# Có chỉ mục nào (kể cả khóa chính, ràng buộc duy nhất) bắt đầu bằng cột này và đang dùng được không.
MSSQL_LEADING = text('''
    SELECT TOP (1) i.name
    FROM sys.indexes i
    JOIN sys.index_columns ic ON ic.object_id=i.object_id AND ic.index_id=i.index_id
    JOIN sys.columns c ON c.object_id=ic.object_id AND c.column_id=ic.column_id
    WHERE i.object_id=OBJECT_ID(:table)
      AND i.type IN (1,2) AND i.is_disabled=0
      AND i.is_hypothetical=0 AND i.has_filter=0
      AND ic.key_ordinal=1 AND c.name=:column
''')


def has_index(connection, table, column):
    if connection.dialect.name == 'mssql':
        return connection.scalar(MSSQL_LEADING, {'table': 'dbo.' + table, 'column': column}) is not None
    return any(
        index['column_names'] and index['column_names'][0] == column
        and not any(key.endswith('_where') and value is not None
                    for key, value in index.get('dialect_options', {}).items())
        for index in inspect(connection).get_indexes(table)
    )


def ensure_indexes(engine):
    """Tạo chỉ mục khai báo trong models.py mà CSDL chưa có; trả về tên các chỉ mục vừa tạo."""
    created = []
    with engine.begin() as connection:
        for table in Base.metadata.sorted_tables:
            for index in sorted(table.indexes, key=lambda item: item.name):
                if not has_index(connection, table.name, index.columns[0].name):
                    index.create(connection)
                    created.append(index.name)
    return created
