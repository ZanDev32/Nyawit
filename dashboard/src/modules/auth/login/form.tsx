
import { fetch } from "@marzneshin/common/utils"
import { LoginSchema, useAuth } from "@marzneshin/modules/auth";
import { useNavigate } from "@tanstack/react-router";
import { useState } from "react";
import { FieldValues, useForm } from "react-hook-form";
import { zodResolver } from '@hookform/resolvers/zod';
import {
    Button,
    Form,
    FormControl,
    FormField,
    FormItem,
    FormLabel,
    FormMessage,
    Input
} from "@marzneshin/common/components";
import { useTranslation } from "react-i18next";
import { FormError } from "./form-error";
import { LoaderIcon } from "lucide-react";

export const LoginForm = () => {
    const { setAuthToken, setSudo } = useAuth();
    const form = useForm({
        resolver: zodResolver(LoginSchema),
        defaultValues: {
            username: '',
            password: '',
        }
    })
    const navigate = useNavigate({ from: '/login' });
    const [error, setError] = useState<string>('');
    const { t } = useTranslation();

    const submit = async (values: FieldValues) => {
        setError('');
        const formData = new FormData();
        formData.append('username', values.username);
        formData.append('password', values.password);
        formData.append('grant_type', 'password');

        try {
            const { access_token, is_sudo } = await fetch('/admins/token', { method: 'post', body: formData });
            setAuthToken(access_token);
            setSudo(is_sudo);
            navigate({ to: '/' });
        } catch (err: any) {
            setError(err.response._data?.detail || t('page.login.generic-error', 'An error occurred'));
        }
    };

    return (
        <Form {...form}>
            <form onSubmit={form.handleSubmit(submit)} className="space-y-4">
                <FormField
                    control={form.control}
                    name="username"
                    render={({ field }) => (
                        <FormItem>
                            <FormLabel>{t('username')}</FormLabel>
                            <FormControl>
                                <Input type="text" autoComplete="username" {...field} />
                            </FormControl>
                            <FormMessage />
                        </FormItem>
                    )}
                />
                <FormField
                    control={form.control}
                    name="password"
                    render={({ field }) => (
                        <FormItem>
                            <FormLabel>{t('password')}</FormLabel>
                            <FormControl>
                                <Input type="password" autoComplete="current-password" {...field} />
                            </FormControl>
                            <FormMessage />
                        </FormItem>
                    )}
                />
                {error && (
                    <FormError
                        title={t('page.login.submission-failed', 'Submission failed')}
                        desc={error}
                    />
                )}
                <Button
                    className="w-full"
                    type="submit"
                    disabled={form.formState.isSubmitting}
                >
                    {form.formState.isSubmitting && (
                        <LoaderIcon className="mr-2 size-4 motion-safe:animate-spin" aria-hidden="true" />
                    )}
                    {t('page.login.sign-in', 'Sign in')}
                </Button>
            </form>
        </Form>
    )
}
