"""MySQL 驱动兼容：使用 PyMySQL 顶替 MySQLdb。"""
try:
    import pymysql

    pymysql.install_as_MySQLdb()
except ImportError:
    pass
