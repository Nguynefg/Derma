"""Cho phép ảnh không gắn tài khoản: ảnh hệ thống tự gửi admin duyệt (kể cả của khách).

Cơ sở dữ liệu cũ tạo cột tblimage_records.user_id là NOT NULL; bản mới để trống được.
"""
from sqlalchemy import inspect, text

from app.database.models import ImageRecord

TABLE = ImageRecord.__table__.name


def ensure_nullable_image_owner(engine):
    with engine.begin() as connection:
        if TABLE not in inspect(connection).get_table_names():
            return {'status': 'no_table'}
        column = next(c for c in inspect(connection).get_columns(TABLE) if c['name'] == 'user_id')
        if column['nullable']:
            return {'status': 'already_nullable'}
        dialect = connection.dialect.name
        if dialect == 'mssql':
            connection.execute(text(f'ALTER TABLE dbo.{TABLE} ALTER COLUMN user_id INT NULL'))
        elif dialect == 'sqlite':
            # SQLite không đổi được NOT NULL tại chỗ: dựng lại bảng theo mô hình mới rồi chép dữ liệu.
            names = ', '.join(c.name for c in ImageRecord.__table__.columns)
            connection.exec_driver_sql('PRAGMA foreign_keys=OFF')
            connection.exec_driver_sql(f'ALTER TABLE {TABLE} RENAME TO {TABLE}_old')
            for index in inspect(connection).get_indexes(f'{TABLE}_old'):
                connection.exec_driver_sql(f'DROP INDEX IF EXISTS "{index["name"]}"')
            ImageRecord.__table__.create(connection)
            connection.exec_driver_sql(
                f'INSERT INTO {TABLE} ({names}) SELECT {names} FROM {TABLE}_old'
            )
            connection.exec_driver_sql(f'DROP TABLE {TABLE}_old')
            connection.exec_driver_sql('PRAGMA foreign_keys=ON')
        else:
            return {'status': 'unsupported_dialect', 'dialect': dialect}
    return {'status': 'altered'}
