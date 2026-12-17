-- ============================================================================
-- 体检康体检管理系统 · 首期 MVP 库表结构
-- 目标数据库 : Oracle 19c  实例 ORCL19
-- 脚本性质   : 空库首次建表（CREATE），可重复执行前请先运行 00_drop_all.sql
-- 设计范围   : 数字字典(22类) / ICD-10疾病编码 / 科室 / 用户 / 角色 / 用户角色
-- 通用规范   :
--   1. 表名统一 T_ 前缀；主键 ID 为 IDENTITY 自增列（Oracle 12.1+）
--   2. 字符串统一 VARCHAR2(n CHAR)，避免 AL32UTF8 下中文按字节截断
--   3. 每张业务表含审计字段与逻辑删除标记 IS_DELETED
--   4. 外键保证引用完整性；高频查询字段建索引
-- 注意       : 本脚本不包含任何 DROP，不会删除已有数据；执行前请确认连接的是
--              专用业务账号且目标 schema 为空。
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 1. 科室表（人员管理、体检业务的基础组织单元）
-- ----------------------------------------------------------------------------
CREATE TABLE T_SYS_DEPT (
    ID            NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    DEPT_CODE     VARCHAR2(50 CHAR)  NOT NULL,
    DEPT_NAME     VARCHAR2(100 CHAR) NOT NULL,
    DEPT_TYPE     VARCHAR2(30 CHAR),
    SORT_NO       NUMBER DEFAULT 0,
    STATUS        NUMBER(1) DEFAULT 1 NOT NULL,
    REMARK        VARCHAR2(500 CHAR),
    CREATED_BY    VARCHAR2(50 CHAR),
    CREATED_AT    DATE DEFAULT SYSDATE,
    UPDATED_BY    VARCHAR2(50 CHAR),
    UPDATED_AT    DATE,
    IS_DELETED    NUMBER(1) DEFAULT 0 NOT NULL,
    CONSTRAINT UK_SYS_DEPT_CODE UNIQUE (DEPT_CODE)
);
COMMENT ON TABLE  T_SYS_DEPT IS '科室表（检查科室/职能科室）';
COMMENT ON COLUMN T_SYS_DEPT.DEPT_CODE IS '科室编码，唯一';
COMMENT ON COLUMN T_SYS_DEPT.DEPT_NAME IS '科室名称';
COMMENT ON COLUMN T_SYS_DEPT.DEPT_TYPE IS '科室类型：CHECK-检查科室，FUNC-职能科室';
COMMENT ON COLUMN T_SYS_DEPT.STATUS IS '状态：1启用 0停用';
COMMENT ON COLUMN T_SYS_DEPT.IS_DELETED IS '逻辑删除：0正常 1已删除';

-- ----------------------------------------------------------------------------
-- 2. 角色表
-- ----------------------------------------------------------------------------
CREATE TABLE T_SYS_ROLE (
    ID            NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ROLE_CODE     VARCHAR2(50 CHAR)  NOT NULL,
    ROLE_NAME     VARCHAR2(100 CHAR) NOT NULL,
    DATA_SCOPE    VARCHAR2(20 CHAR) DEFAULT 'ALL',
    STATUS        NUMBER(1) DEFAULT 1 NOT NULL,
    REMARK        VARCHAR2(500 CHAR),
    CREATED_BY    VARCHAR2(50 CHAR),
    CREATED_AT    DATE DEFAULT SYSDATE,
    UPDATED_BY    VARCHAR2(50 CHAR),
    UPDATED_AT    DATE,
    IS_DELETED    NUMBER(1) DEFAULT 0 NOT NULL,
    CONSTRAINT UK_SYS_ROLE_CODE UNIQUE (ROLE_CODE)
);
COMMENT ON TABLE  T_SYS_ROLE IS '系统角色表（总检医师/收费员/登记员/管理员等）';
COMMENT ON COLUMN T_SYS_ROLE.DATA_SCOPE IS '数据范围：ALL全部 DEPT本科室 SELF本人';

-- ----------------------------------------------------------------------------
-- 3. 用户表（体检医师、收费员、管理员等登录账号）
-- ----------------------------------------------------------------------------
CREATE TABLE T_SYS_USER (
    ID              NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    USERNAME        VARCHAR2(50 CHAR)  NOT NULL,
    PASSWORD_HASH   VARCHAR2(200 CHAR),
    REAL_NAME       VARCHAR2(50 CHAR)  NOT NULL,
    GENDER          VARCHAR2(10 CHAR),
    PHONE           VARCHAR2(30 CHAR),
    DEPT_ID         NUMBER,
    TITLE           VARCHAR2(50 CHAR),
    STATUS          NUMBER(1) DEFAULT 1 NOT NULL,
    LAST_LOGIN_AT   DATE,
    CREATED_BY      VARCHAR2(50 CHAR),
    CREATED_AT      DATE DEFAULT SYSDATE,
    UPDATED_BY      VARCHAR2(50 CHAR),
    UPDATED_AT      DATE,
    IS_DELETED      NUMBER(1) DEFAULT 0 NOT NULL,
    CONSTRAINT UK_SYS_USERNAME UNIQUE (USERNAME),
    CONSTRAINT FK_USER_DEPT FOREIGN KEY (DEPT_ID) REFERENCES T_SYS_DEPT (ID)
);
COMMENT ON TABLE  T_SYS_USER IS '系统用户表（体检中心工作人员账号）';
COMMENT ON COLUMN T_SYS_USER.PASSWORD_HASH IS '密码哈希（后端 bcrypt/pbkdf2 生成，不存明文）';
COMMENT ON COLUMN T_SYS_USER.TITLE IS '职称，如：总检医师、主治医师、护士';
COMMENT ON COLUMN T_SYS_USER.STATUS IS '状态：1启用 0停用';

-- ----------------------------------------------------------------------------
-- 4. 用户-角色关联表
-- ----------------------------------------------------------------------------
CREATE TABLE T_SYS_USER_ROLE (
    ID            NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    USER_ID       NUMBER NOT NULL,
    ROLE_ID       NUMBER NOT NULL,
    CREATED_AT    DATE DEFAULT SYSDATE,
    CONSTRAINT UK_USER_ROLE UNIQUE (USER_ID, ROLE_ID),
    CONSTRAINT FK_UR_USER FOREIGN KEY (USER_ID) REFERENCES T_SYS_USER (ID),
    CONSTRAINT FK_UR_ROLE FOREIGN KEY (ROLE_ID) REFERENCES T_SYS_ROLE (ID)
);
COMMENT ON TABLE T_SYS_USER_ROLE IS '用户角色关联表';

-- ----------------------------------------------------------------------------
-- 5. 数字字典分类表（截图中 22 个标签页：费别/性别/.../岗位工种）
-- ----------------------------------------------------------------------------
CREATE TABLE T_DICT_TYPE (
    ID            NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    TYPE_CODE     VARCHAR2(50 CHAR)  NOT NULL,
    TYPE_NAME     VARCHAR2(100 CHAR) NOT NULL,
    SORT_NO       NUMBER DEFAULT 0,
    REMARK        VARCHAR2(500 CHAR),
    CREATED_BY    VARCHAR2(50 CHAR),
    CREATED_AT    DATE DEFAULT SYSDATE,
    UPDATED_BY    VARCHAR2(50 CHAR),
    UPDATED_AT    DATE,
    IS_DELETED    NUMBER(1) DEFAULT 0 NOT NULL,
    CONSTRAINT UK_DICT_TYPE_CODE UNIQUE (TYPE_CODE)
);
COMMENT ON TABLE  T_DICT_TYPE IS '数字字典分类表（22 类基础字典）';
COMMENT ON COLUMN T_DICT_TYPE.TYPE_CODE IS '分类编码，如 GENDER、PROTECTION_MEASURE';
COMMENT ON COLUMN T_DICT_TYPE.TYPE_NAME IS '分类名称，如 性别、防护措施';

-- ----------------------------------------------------------------------------
-- 6. 数字字典项表（每个分类下的代码/拼音码/名称）
-- ----------------------------------------------------------------------------
CREATE TABLE T_DICT_ITEM (
    ID            NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    TYPE_CODE     VARCHAR2(50 CHAR)  NOT NULL,
    ITEM_CODE     VARCHAR2(50 CHAR)  NOT NULL,
    PINYIN_CODE   VARCHAR2(100 CHAR),
    ITEM_NAME     VARCHAR2(200 CHAR) NOT NULL,
    SORT_NO       NUMBER DEFAULT 0,
    IS_DEFAULT    NUMBER(1) DEFAULT 0 NOT NULL,
    IS_DISABLED   NUMBER(1) DEFAULT 0 NOT NULL,
    REMARK        VARCHAR2(500 CHAR),
    CREATED_BY    VARCHAR2(50 CHAR),
    CREATED_AT    DATE DEFAULT SYSDATE,
    UPDATED_BY    VARCHAR2(50 CHAR),
    UPDATED_AT    DATE,
    IS_DELETED    NUMBER(1) DEFAULT 0 NOT NULL,
    CONSTRAINT UK_DICT_ITEM UNIQUE (TYPE_CODE, ITEM_CODE),
    CONSTRAINT FK_DICT_ITEM_TYPE FOREIGN KEY (TYPE_CODE) REFERENCES T_DICT_TYPE (TYPE_CODE)
);
COMMENT ON TABLE  T_DICT_ITEM IS '数字字典项表（代码、拼音码、代码名称、排序、默认、作废）';
COMMENT ON COLUMN T_DICT_ITEM.ITEM_CODE IS '字典代码，如 1、ES、FHKZ';
COMMENT ON COLUMN T_DICT_ITEM.PINYIN_CODE IS '拼音码/助记码，如 HMJ、FHKZ';
COMMENT ON COLUMN T_DICT_ITEM.IS_DEFAULT IS '是否默认项：1是 0否';
COMMENT ON COLUMN T_DICT_ITEM.IS_DISABLED IS '是否作废：1作废 0正常';
CREATE INDEX IDX_DICT_ITEM_TYPE ON T_DICT_ITEM (TYPE_CODE, SORT_NO);

-- ----------------------------------------------------------------------------
-- 7. ICD-10 疾病分类（章）表（截图左侧 22 个分类树节点）
-- ----------------------------------------------------------------------------
CREATE TABLE T_ICD_CATEGORY (
    ID            NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    CATEGORY_CODE VARCHAR2(20 CHAR)  NOT NULL,
    CATEGORY_NAME VARCHAR2(200 CHAR) NOT NULL,
    SORT_NO       NUMBER DEFAULT 0,
    CREATED_BY    VARCHAR2(50 CHAR),
    CREATED_AT    DATE DEFAULT SYSDATE,
    UPDATED_BY    VARCHAR2(50 CHAR),
    UPDATED_AT    DATE,
    IS_DELETED    NUMBER(1) DEFAULT 0 NOT NULL,
    CONSTRAINT UK_ICD_CATEGORY_CODE UNIQUE (CATEGORY_CODE)
);
COMMENT ON TABLE T_ICD_CATEGORY IS 'ICD-10 疾病分类（章）表，共 22 章';

-- ----------------------------------------------------------------------------
-- 8. ICD-10 疾病编码表（截图共 35589 条；首期样本，后续全量导入）
-- ----------------------------------------------------------------------------
CREATE TABLE T_ICD_DISEASE (
    ID            NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ICD_CODE      VARCHAR2(50 CHAR)  NOT NULL,
    ICD_NAME      VARCHAR2(500 CHAR) NOT NULL,
    PINYIN_CODE   VARCHAR2(100 CHAR),
    QUERY_CODE    VARCHAR2(100 CHAR),
    CATEGORY_CODE VARCHAR2(20 CHAR),
    PARENT_CODE   VARCHAR2(50 CHAR),
    SORT_NO       NUMBER DEFAULT 0,
    IS_ENABLED    NUMBER(1) DEFAULT 1 NOT NULL,
    CREATED_BY    VARCHAR2(50 CHAR),
    CREATED_AT    DATE DEFAULT SYSDATE,
    UPDATED_BY    VARCHAR2(50 CHAR),
    UPDATED_AT    DATE,
    IS_DELETED    NUMBER(1) DEFAULT 0 NOT NULL,
    CONSTRAINT UK_ICD_CODE UNIQUE (ICD_CODE),
    CONSTRAINT FK_ICD_CATEGORY FOREIGN KEY (CATEGORY_CODE) REFERENCES T_ICD_CATEGORY (CATEGORY_CODE)
);
COMMENT ON TABLE  T_ICD_DISEASE IS 'ICD-10 疾病编码一览表（按章分类，支持层级父编码）';
COMMENT ON COLUMN T_ICD_DISEASE.ICD_CODE IS '疾病编码，如 A00.000、A00.000x001';
COMMENT ON COLUMN T_ICD_DISEASE.ICD_NAME IS '疾病名称';
COMMENT ON COLUMN T_ICD_DISEASE.PINYIN_CODE IS '拼音首字母码，如 HLYYQHLH（截图“代码”列）';
COMMENT ON COLUMN T_ICD_DISEASE.QUERY_CODE IS '查询代码（预留，截图中多为“-”）';
COMMENT ON COLUMN T_ICD_DISEASE.CATEGORY_CODE IS '所属 ICD 章编码，如 A00-B99';
COMMENT ON COLUMN T_ICD_DISEASE.PARENT_CODE IS '上级疾病编码，用于层级展开';
COMMENT ON COLUMN T_ICD_DISEASE.IS_ENABLED IS '是否启用：1启用 0停用';
CREATE INDEX IDX_ICD_CATEGORY ON T_ICD_DISEASE (CATEGORY_CODE);
CREATE INDEX IDX_ICD_PINYIN   ON T_ICD_DISEASE (PINYIN_CODE);
CREATE INDEX IDX_ICD_NAME      ON T_ICD_DISEASE (ICD_NAME);
CREATE INDEX IDX_ICD_PARENT    ON T_ICD_DISEASE (PARENT_CODE);

-- ============================================================================
-- 建表完成。种子数据见 02_seed_dict.sql；管理员账号由后端首次启动自动初始化。
-- ============================================================================
