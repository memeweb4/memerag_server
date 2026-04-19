from django.db import models

class LLMConfig(models.Model):
    PROVIDER_CHOICES = [
        ('openai', 'OpenAI'),
        ('anthropic', 'Anthropic'),
    ]

    name = models.CharField(max_length=100, unique=True, verbose_name="Configuration Name")
    provider = models.CharField(max_length=20, choices=PROVIDER_CHOICES, default='openai', verbose_name="Provider")
    model_name = models.CharField(max_length=100, verbose_name="LLM Model Name")
    base_url = models.URLField(verbose_name="Base URL")
    api_key = models.CharField(max_length=255, verbose_name="API Key")
    system_prompt = models.TextField(verbose_name="System Prompt", default="You are a universal AI assistant. Please use citations when referencing information in your responses.")
    is_active = models.BooleanField(default=False, verbose_name="Is Active")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        # Ensure only one configuration is in active state
        if self.is_active:
            LLMConfig.objects.filter(is_active=True).exclude(pk=self.pk).update(is_active=False)
        super().save(*args, **kwargs)
