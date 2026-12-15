-- Only for the disposable MySQL service in ci/compose.yaml.
-- No application tables, business rows, migration scripts or writeable views.
CREATE VIEW sys_storage AS
SELECT NULL id, NULL name, NULL code, NULL type, NULL access_key, NULL secret_key,
       NULL endpoint, NULL bucket_name, NULL domain, NULL multipart_upload_threshold,
       NULL multipart_upload_part_size, NULL multipart_temp_dir, NULL recycle_bin_enabled,
       NULL recycle_bin_path, NULL description, NULL is_default, NULL sort, NULL status,
       NULL create_user, NULL create_time, NULL update_user, NULL update_time, NULL deleted
WHERE FALSE;

CREATE VIEW sys_sms_config AS
SELECT NULL id, NULL name, NULL supplier, NULL access_key, NULL secret_key,
       NULL signature, NULL template_id, NULL weight, NULL retry_interval, NULL max_retries,
       NULL maximum, NULL supplier_config, NULL is_default, NULL status,
       NULL create_user, NULL create_time, NULL update_user, NULL update_time, NULL deleted
WHERE FALSE;

CREATE VIEW sys_log AS
SELECT NULL id, NULL trace_id, NULL description, NULL module, NULL request_url,
       NULL request_method, NULL request_headers, NULL request_body, NULL status_code,
       NULL response_headers, NULL response_body, NULL time_taken, NULL ip, NULL address,
       NULL browser, NULL os, NULL status, NULL error_msg, NULL create_user, NULL create_time
WHERE FALSE;

CREATE VIEW sys_notice AS
SELECT NULL id, NULL title, NULL content, NULL type, NULL notice_scope, NULL notice_users,
       NULL notice_methods, NULL is_timing, NULL publish_time, NULL is_top, NULL status,
       NULL create_user, NULL create_time, NULL update_user, NULL update_time, NULL deleted
WHERE FALSE;
