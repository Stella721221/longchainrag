import { LockOutlined } from "@ant-design/icons";
import { App as AntApp, Button, Card, Form, Input } from "antd";
import { useState } from "react";
import client, { apiErrorMessage } from "../api/client";

interface FormValues {
  old_password: string;
  new_password: string;
  confirm: string;
}

export default function Profile() {
  const { message } = AntApp.useApp();
  const [form] = Form.useForm();
  const [loading, setLoading] = useState(false);

  const onFinish = async (values: FormValues) => {
    setLoading(true);
    try {
      await client.post("/auth/change-password", {
        old_password: values.old_password,
        new_password: values.new_password,
      });
      message.success("密码修改成功");
      form.resetFields();
    } catch (e) {
      message.error(apiErrorMessage(e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="admin-page" style={{ display: "flex", justifyContent: "center" }}>
      <Card title="修改密码" style={{ width: 440, height: "fit-content", marginTop: 48 }}>
        <Form form={form} onFinish={onFinish} size="large" layout="vertical">
          <Form.Item
            name="old_password"
            label="原密码"
            rules={[{ required: true, message: "请输入原密码" }]}
          >
            <Input.Password prefix={<LockOutlined />} placeholder="原密码" />
          </Form.Item>
          <Form.Item
            name="new_password"
            label="新密码"
            rules={[
              { required: true, message: "请输入新密码" },
              { min: 8, message: "至少 8 位" },
              {
                pattern: /^(?=.*[A-Za-z])(?=.*\d).+$/,
                message: "需同时包含字母和数字",
              },
            ]}
          >
            <Input.Password prefix={<LockOutlined />} placeholder="新密码（≥8 位，含字母和数字）" />
          </Form.Item>
          <Form.Item
            name="confirm"
            label="确认新密码"
            dependencies={["new_password"]}
            rules={[
              { required: true, message: "请再次输入新密码" },
              ({ getFieldValue }) => ({
                validator(_, value) {
                  if (!value || getFieldValue("new_password") === value) {
                    return Promise.resolve();
                  }
                  return Promise.reject(new Error("两次输入的密码不一致"));
                },
              }),
            ]}
          >
            <Input.Password prefix={<LockOutlined />} placeholder="确认新密码" />
          </Form.Item>
          <Form.Item style={{ marginBottom: 0 }}>
            <Button type="primary" htmlType="submit" block loading={loading}>
              确认修改
            </Button>
          </Form.Item>
        </Form>
      </Card>
    </div>
  );
}
