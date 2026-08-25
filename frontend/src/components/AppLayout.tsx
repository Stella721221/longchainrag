import {
  DatabaseOutlined,
  LogoutOutlined,
  MessageOutlined,
  UserOutlined,
} from "@ant-design/icons";
import { Avatar, Button, Dropdown, Layout, Menu, Space } from "antd";
import { Outlet, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../stores/auth";

const { Header, Content } = Layout;

export default function AppLayout() {
  const user = useAuth((s) => s.user);
  const navigate = useNavigate();
  const location = useLocation();

  const selectedKey = location.pathname.startsWith("/admin") ? "admin" : "chat";
  const menuItems = [
    { key: "chat", icon: <MessageOutlined />, label: "智能问答" },
    ...(user?.is_admin
      ? [{ key: "admin", icon: <DatabaseOutlined />, label: "知识库管理" }]
      : []),
  ];

  return (
    <Layout style={{ minHeight: "100vh" }}>
      <Header className="app-header">
        <div className="app-logo" onClick={() => navigate("/")}>
          🛒 电商知识库问答
        </div>
        <Menu
          theme="dark"
          mode="horizontal"
          selectedKeys={[selectedKey]}
          items={menuItems}
          onClick={({ key }) =>
            navigate(key === "admin" ? "/admin/documents" : "/")
          }
          style={{ flex: 1, minWidth: 0 }}
        />
        <Dropdown
          menu={{
            items: [
              { key: "profile", icon: <UserOutlined />, label: "修改密码" },
              { type: "divider" },
              { key: "logout", icon: <LogoutOutlined />, label: "退出登录" },
            ],
            onClick: ({ key }) => {
              if (key === "logout") {
                useAuth.getState().logout();
                navigate("/login");
              } else {
                navigate("/profile");
              }
            },
          }}
        >
          <Button type="text" style={{ color: "#fff" }}>
            <Space>
              <Avatar size="small" icon={<UserOutlined />} />
              {user?.username}
            </Space>
          </Button>
        </Dropdown>
      </Header>
      <Content className="app-main">
        <Outlet />
      </Content>
    </Layout>
  );
}
