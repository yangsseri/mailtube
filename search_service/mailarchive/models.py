from django.db import models
from django.contrib.postgres.fields import ArrayField


class MailTransferManifest(models.Model):
    local_path = models.TextField(null=True)
    remote_path = models.TextField()
    backup_date = models.DateField(null=True)
    status = models.CharField(max_length=24)
    class Meta:
        managed = False
        db_table = "mail_transfer_manifest"


class MailAccountMaster(models.Model):
    mail_user_seq = models.BigIntegerField(null=True)
    email_address = models.TextField(null=True)
    employee_number = models.TextField(null=True)
    employee_name = models.TextField(null=True)
    class Meta:
        managed = False
        db_table = "mail_account_master"


class MailMessageMetadata(models.Model):
    manifest = models.OneToOneField(MailTransferManifest, db_column="manifest_id", on_delete=models.DO_NOTHING)
    mailbox_account_id = models.TextField(null=True)
    mailbox_address = models.TextField(null=True)
    employee_number = models.TextField(null=True)
    employee_name = models.TextField(null=True)
    mail_direction = models.CharField(max_length=16)
    is_internal = models.BooleanField(default=False)
    message_id = models.TextField(null=True)
    subject = models.TextField(null=True)
    sent_at = models.DateTimeField(null=True)
    received_at = models.DateTimeField(null=True)
    effective_mail_at = models.DateTimeField(null=True)
    mail_from = ArrayField(models.TextField(), default=list)
    mail_to = ArrayField(models.TextField(), default=list)
    mail_cc = ArrayField(models.TextField(), default=list)
    mail_bcc = ArrayField(models.TextField(), default=list)
    thread_key = models.CharField(max_length=64, null=True)
    body_text = models.TextField(null=True)
    body_html = models.TextField(null=True)
    attachment_count = models.IntegerField(default=0)
    @property
    def display_mail_at(self):
        return self.effective_mail_at or self.received_at or self.sent_at
    class Meta:
        managed = False
        db_table = "mail_message_metadata"


class MailAttachmentMetadata(models.Model):
    message_metadata = models.ForeignKey(MailMessageMetadata, db_column="message_metadata_id", on_delete=models.DO_NOTHING)
    sequence_no = models.IntegerField()
    filename = models.TextField(null=True)
    content_type = models.TextField()
    size_bytes = models.BigIntegerField(default=0)
    content_id = models.TextField(null=True)
    content_disposition = models.CharField(max_length=16, null=True)
    is_inline = models.BooleanField(default=False)
    referenced_by_html = models.BooleanField(default=False)
    sha256 = models.CharField(max_length=64, null=True)
    class Meta:
        managed = False
        db_table = "mail_attachment_metadata"


class MailAttachmentBlob(models.Model):
    sha256 = models.CharField(max_length=64, primary_key=True)
    size_bytes = models.BigIntegerField()
    storage_path = models.TextField(null=True)
    class Meta:
        managed = False
        db_table = "mail_attachment_blob"


class MailSearchAudit(models.Model):
    username = models.TextField()
    action = models.CharField(max_length=32)
    message_metadata_id = models.BigIntegerField(null=True)
    attachment_id = models.BigIntegerField(null=True)
    query_params = models.JSONField(default=dict)
    client_ip = models.GenericIPAddressField(null=True)
    user_agent = models.TextField(null=True)
    http_method = models.CharField(max_length=10, null=True)
    request_path = models.TextField(null=True)
    result = models.CharField(max_length=16, default="SUCCESS")
    detail = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        managed = False
        db_table = "mail_search_audit"


class MailEvidenceEvent(models.Model):
    manifest_id = models.BigIntegerField()
    event_type = models.CharField(max_length=32)
    event_at = models.DateTimeField()
    actor = models.TextField()
    local_path = models.TextField(null=True)
    size_bytes = models.BigIntegerField(null=True)
    sha256 = models.CharField(max_length=64, null=True)
    expected_sha256 = models.CharField(max_length=64, null=True)
    result = models.CharField(max_length=16)
    details = models.JSONField(default=dict)
    class Meta:
        managed = False
        db_table = "mail_evidence_event"


class MailInlineDownload(models.Model):
    manifest_id = models.BigIntegerField()
    source_url = models.TextField()
    status = models.CharField(max_length=24)
    attempt_count = models.IntegerField(default=0)
    http_status = models.IntegerField(null=True)
    content_type = models.TextField(null=True)
    size_bytes = models.BigIntegerField(null=True)
    sha256 = models.CharField(max_length=64, null=True)
    error_message = models.TextField(null=True)
    started_at = models.DateTimeField(null=True)
    finished_at = models.DateTimeField(null=True)
    created_at = models.DateTimeField()
    class Meta:
        managed = False
        db_table = "mail_inline_download"


class MailSystemSetting(models.Model):
    setting_key = models.CharField(max_length=120, primary_key=True)
    setting_value = models.TextField()
    value_type = models.CharField(max_length=24, default="text")
    description = models.TextField(null=True)
    updated_by = models.TextField(null=True)
    updated_at = models.DateTimeField()
    class Meta:
        managed = False
        db_table = "mail_system_setting"
